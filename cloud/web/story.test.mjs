import {test} from "node:test"
import assert from "node:assert/strict"
import {moveScene,sceneCaptions} from "./app/story.ts"

test("captions keep empty scenes and Myanmar text",()=>{
  assert.deepEqual(sceneCaptions("မင်္ဂလာပါ\r\n\r\nLake\n",3),["မင်္ဂလာပါ","","Lake"])
  assert.deepEqual(sceneCaptions("",2),[])
})
test("reject excess lines and unsafe formatting",()=>{
  for (const text of ["a\nb","{a}","x".repeat(81),"a\\b"]) assert.throws(()=>sceneCaptions(text,1))
})
test("move within bounds without mutating state",()=>{
  const original = ["A","B","C"]
  assert.deepEqual(moveScene(original,1,-1),["B","A","C"])
  assert.deepEqual(moveScene(original,0,-1),["A","B","C"])
  assert.deepEqual(original,["A","B","C"])
})

test("duplicate images retain their own timing and caption",()=>{
  const a={id:"same",seconds:1,caption:"A"}
  const b={id:"same",seconds:7,caption:"B"}
  assert.deepEqual(moveScene([a,b],0,1),[b,a])
})

import {registrationError} from "./app/registration.ts"

test("registration errors distinguish backend and upstream responses without echoing data",async()=>{
  const error = body => registrationError(new Response(body,{status:403}))
  const rejected = reason => error(JSON.stringify({detail:"Origin rejected",reason}))
  assert.match(await rejected("context"),/403\/context/)
  assert.match(await rejected("private data"),/403\/legacy/)
  assert.match(await error("<html>denied</html>"),/403\/unidentified/)
  assert.match(await registrationError(new Response(null,{status:502})),/HTTP 502/)
})

test("identify the sign-in stage without revealing response data",async()=>{
  const error = (path,status,body="private") => registrationError(new Response(body,{status}),path)
  assert.match(await error("login",401),/login\/401/)
  assert.match(await error("me",401),/me\/401/)
  assert.match(await error("studio",500),/studio\/500/)
  assert.match(await error("admin",502),/admin\/502/)
  assert.match(await error("login",403,'{"detail":"Origin rejected","reason":"host"}'),/Sign-in blocked .*403\/host/)
  assert.match(await error("login",403),/403\/unidentified/)
  assert.doesNotMatch(await error("login",500),/private/)
})

import {pausedReason} from "./app/wanStatus.ts"
test("preview distinguishes stale submissions, paused checks and live tasks",()=>{
  const job={status:"kie_sending",created:0,lease:180}
  assert.equal(pausedReason(job,false,false,200),"Checking expired submission")
  assert.equal(pausedReason(job,true,false,179),"")
  assert.equal(pausedReason({...job,status:"wave_waiting"},true,false,200),"Result checks paused")
  assert.equal(pausedReason({...job,status:"kie_queued"},false,true,200),"Provider offline")
  assert.equal(pausedReason({...job,status:"failed"},false,false,200),"")
})
