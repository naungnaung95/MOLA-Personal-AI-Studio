import json
import logging
import os
from threading import Thread
import shutil
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import storage
from db import now, transaction
from main import credit, event, store_asset


FRAME_SIZES = {"16:9": (1280, 720), "9:16": (720, 1280)}


def frame_size(story):
    ratio = story.get("frame_ratio", "16:9")
    if ratio not in FRAME_SIZES:
        raise ValueError("Invalid frame ratio")
    return FRAME_SIZES[ratio]


def durations(story):
    return story.get("durations") or [story["seconds"]] * len(story["images"])


def soundtrack(root, story):
    args = []
    streams = []
    for role in ("voice", "music"):
        if story.get(role):
            name = role + ".wav"
            (root / name).write_bytes(storage.read(story[role]))
            args.extend(["-i", name])
            gain = 0.20 if role == "music" and story.get("voice") else 0.78
            streams.append(f"[{len(streams)+1}:a]aresample=48000,volume={gain}[{role}]")
    if not args:
        return ["-map", "0:v", "-an"]
    labels = "".join(f"[{role}]" for role in ("voice", "music") if story.get(role))
    seconds = sum(durations(story))
    streams.append(f"{labels}amix=inputs={len(streams)}:normalize=0:duration=longest,"
                   f"apad,atrim=duration={seconds}[mix]")
    return [*args, "-filter_complex", ";".join(streams), "-map", "0:v", "-map", "[mix]",
            "-c:a", "aac", "-b:a", "160k"]


def report_progress(job, percent):
    with transaction() as db:
        db.run("""UPDATE jobs SET progress=:p
                  WHERE id=:i AND attempts=:a AND status='running'""",
               p=percent, i=job["id"], a=job["attempts"])


def render(story, job=None):
    with TemporaryDirectory() as folder:
        root = Path(folder)
        if shutil.disk_usage(root).free < 600_000_000:
            raise OSError("Low disk")
        parts = []
        lengths = durations(story)
        total = sum(lengths)
        encoded = 0
        width, height = frame_size(story)
        for i,key in enumerate(story["images"]):
            photo = root/f"{i}.jpg"
            source = storage.read(key)
            frames = lengths[i]*24
            filters = (f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                       f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,"
                       f"zoompan=z='1+0.05*on/{frames}':x='iw/2-iw/zoom/2':"
                       f"y='ih/2-ih/zoom/2':d={frames}:s={width}x{height}:fps=24,"
                       f"fade=in:0:5,fade=out:{frames-5}:5")
            input_args = []
            if story.get("ai_consent"):
                from ai_video import generate
                photo = root / "generated.mp4"
                generate(job, story, source, (width, height), photo, report_progress)
                input_args = ["-protocol_whitelist", "file", "-f", "mov", "-threads", "2"]
                filters = (f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                           f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,"
                           "setpts=PTS-STARTPTS,fps=24,tpad=stop_mode=clone:stop_duration=0.25,"
                           f"trim=end_frame={frames}")
            else:
                photo.write_bytes(source)
            lines = story.get("captions", [])
            if i < len(lines) and lines[i].strip():
                # A text file keeps customer text out of the filter grammar.
                cue = f"1\n00:00:00,000 --> 00:00:11,000\n{lines[i]}\n"
                (root / "scene.srt").write_text(cue, encoding="utf-8")
                filters += (",subtitles=scene.srt:force_style='FontName=Noto Sans Myanmar,"
                            "FontSize=18,Outline=2,MarginV=22'")
            subprocess.run(["ffmpeg","-loglevel","error","-nostdin",*input_args,"-i",photo.name,"-an","-map","0:v:0",
                            "-vf",filters,"-pix_fmt","yuv420p","-c:v","libx264",
                            "-threads","2","-preset","veryfast",f"{i}.mp4"],
                           cwd=root,timeout=60,check=True)
            # Reserve the last 10% for muxing, validation and storage.
            encoded += lengths[i]
            if job:
                report_progress(job, 90 * encoded // total)
            parts.append(f"file '{i}.mp4'\n")
        (root/"list.txt").write_text("".join(parts))
        subprocess.run(["ffmpeg","-loglevel","error","-nostdin","-f","concat","-safe","1",
                        "-i","list.txt",*soundtrack(root, story),"-c:v","copy","-movflags","+faststart","out.mp4"],
                       cwd=root,timeout=60,check=True)
        streams = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams",
                          "-of","json","out.mp4"],cwd=root,timeout=15))["streams"]
        info = streams[0]
        if story.get("voice") or story.get("music"):
            if len(streams) != 2 or streams[1]["codec_name"] != "aac" or abs(
                    float(streams[1]["duration"]) - sum(durations(story))) > 0.1:
                raise ValueError("Invalid soundtrack")
        if (info["width"],info["height"],info["codec_name"])!=(width,height,"h264") or abs(
                float(info["duration"])-sum(durations(story)))>0.1:
            raise ValueError("Invalid render")
        return (root/"out.mp4").read_bytes()


def check_render_hold(db, row):
    from billing import open_hold
    if json.loads(row["payload"]).get("admin_free") is True:
        return True
    if open_hold(db, row["owner"], row["id"], 1):
        return True
    db.run("UPDATE jobs SET status='failed',progress=0,lease=0 WHERE id=:i", i=row["id"])
    event(db,row["id"],"wan_error:billing")
    return False


def claim():
    with transaction() as db:
        row = db.one("""SELECT * FROM jobs WHERE status='queued'
            OR (status='running' AND lease<:n) ORDER BY created LIMIT 1""" +
            (" FOR UPDATE SKIP LOCKED" if db.lock else ""),n=now())
        if row:
            if not check_render_hold(db,row):
                return None
            row["attempts"] += 1
            db.run("UPDATE jobs SET status='running',progress=0,attempts=:a,lease=:l WHERE id=:i",
                   i=row["id"],a=row["attempts"],l=now()+1500)
            event(db,row["id"],"running")
        return row


def finish(row,data):
    key,owner = row["id"],row["owner"]
    with transaction() as db:
        db.one("SELECT id FROM users WHERE id=:o"+db.lock,o=owner)
        if not db.one("SELECT id FROM jobs WHERE id=:i AND attempts=:a AND status='running'"+db.lock,
                      i=key,a=row["attempts"]):
            return
        # Only the server can set this when the job is queued. Legacy jobs have a hold.
        waived = json.loads(row["payload"]).get("admin_free") is True
        if not check_render_hold(db,row):
            return
        result = None
        if data:
            result = store_asset(db,owner,"video",data)
            if not waived:
                credit(db,owner,"capture:"+key,-1,-1)
            status = "complete"
        elif row["attempts"]>=3:
            if not waived:
                credit(db,owner,"release:"+key,0,-1)
            status = "failed"
        else:
            status = "queued"
        db.run("UPDATE jobs SET status=:s,result=:r,progress=:p WHERE id=:i",
               s=status, r=result, p=100 if status=="complete" else 0, i=key)
        event(db,key,status)


def tick():
    job = claim()
    if not job:
        return False
    try:
        finish(job,render(json.loads(job["payload"]), job) if job["attempts"]<=3 else None)
    except Exception as exc:
        logging.error(json.dumps({"job":job["id"],"error":type(exc).__name__}))
        finish(job,None)
    return True


def preview_recovery():
    # video-studio.sh runs this renderer even without provider profiles.
    # Use a separate DB transaction so FFmpeg cannot delay expired lease checks.
    from kie_worker import sweep_stale
    while True:
        try:
            recovered = sweep_stale()
            if recovered:
                logging.info("Recovered %d expired Wan submissions", recovered)
        except Exception as exc:
            logging.warning("Preview recovery failed (%s)", type(exc).__name__)
        time.sleep(60)


if __name__=="__main__":
    if os.getenv("MOLA_WORKER") == "render":
        Thread(target=preview_recovery, daemon=True, name="wan-recovery").start()
    while True:
        if not tick():
            time.sleep(3)
