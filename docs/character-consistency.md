# Character consistency

## Recommended method

1. Use a clear reference image showing face, hairstyle, clothing and body proportions.
2. Create a Character Bible with stable physical traits and wardrobe.
3. Reuse the exact same Character Bible in every scene prompt.
4. Generate Scene 1 with the original image as I2V input.
5. Extract Scene 1's final frame with `runpod/extract_last_frame.sh`.
6. Use that frame as Scene 2's I2V input.
7. Repeat for Scene 3.
8. Inspect identity across scenes. If it drifts, retry from the original reference or a better matching frame.

## Prompt template

```text
Use the same character identity as the supplied reference image.
Preserve face shape, facial proportions, eyes, nose, mouth, skin tone,
hairstyle, hair colour, age appearance, body proportions, clothing and
accessories. Do not redesign or morph the character.

Scene action: [specific action]
Environment: [location]
Camera: [shot size and movement]
Lighting: [lighting]
Duration: 5 seconds.
```

## Limits

Image conditioning is not the same as a hard identity lock. Chaining last frames can improve continuity but can accumulate errors. A compatible character LoRA or a dedicated identity/reference-conditioning node graph may improve results, but compatibility must be tested with the exact Wan model and ComfyUI version. Use only images and voice references you have rights/permission to use.
