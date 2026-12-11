# Character continuity for a 15-second story

1. Upload one clear reference image with visible face and clothing.
2. Complete `character_bible.template.txt`; save your own private copy locally.
3. Reuse the same Character Bible wording in all three scenes.
4. Scene 1: image-to-video from the original reference.
5. Extract Scene 1's last frame with `runpod/extract_last_frame.sh`.
6. Scene 2: image-to-video from Scene 1's last frame.
7. Extract Scene 2's last frame.
8. Scene 3: image-to-video from Scene 2's last frame.
9. Review face, hair, clothing and body proportions. If drift occurs, retry from the original reference or a better matching frame.

Example prompt structure:
[Character Bible]
Scene action: ...
Environment: ...
Camera: ...
Lighting: ...
Duration: 5 seconds. Preserve the same character identity and clothing.

Limitations: Wan TI2V image conditioning is not a hard identity lock. Chaining frames can improve visual continuity but may accumulate drift. For stronger identity control, test a compatible character LoRA or dedicated reference-conditioning workflow, and verify exact model/node compatibility. Never assume an arbitrary LoRA works with TI2V 5B.
