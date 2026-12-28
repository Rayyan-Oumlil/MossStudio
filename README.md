# MOSS Studio

A local studio for making images and short videos on your own graphics card. It is a small
window on top of [ComfyUI](https://github.com/comfyanonymous/ComfyUI): write a prompt, or
drop a photo and say what should change. The interface is in French.

An independent front end, not affiliated with the MOSS, Wan or ComfyUI teams.

![The studio before the first image (ComfyUI not running)](docs/screenshot.png)

## What it does

- **Text to image**, in three speeds: 4, 16 or 25 steps.
- **Photo editing by sentence.** The original photo can be kept as a second reference.
- **Video** from a prompt or from a photo, at 24 frames per second, without sound.
- **Dictation** with faster-whisper on your machine, with an option to translate to English.
- **A gallery** of what you chose to save.

## Privacy

The server listens on `127.0.0.1` only, and refuses foreign hosts and cross-site requests.
Uploads and previews live in ComfyUI's temp folder and are deleted once used. An image or a
video is kept only when you click **Télécharger**.

## You need

- Windows, with Edge or Chrome
- ComfyUI with its `venv`, in `~/ComfyUI` or wherever `MOSS_COMFY_DIR` points
- For dictation, `faster-whisper` installed in that `venv` (about 480 MB on first use)
- These model files:

| ComfyUI folder | Files |
| --- | --- |
| `models/diffusion_models` | `moss_image_sft_int8_convrot.safetensors`, `wan2.2_ti2v_5B_fp16.safetensors` |
| `models/text_encoders` | `qwen3.5_9b_w4a8_gptq.safetensors`, `umt5_xxl_fp8_e4m3fn_scaled.safetensors` |
| `models/vae` | `flux2-vae_small.safetensors`, `wan2.2_vae.safetensors` |
| `models/loras` | `moss_sft_4step_rank_64_lora_comfyui.safetensors`, `moss_image_edit_lora_rank_64_bf16.safetensors` |

## Run it

Double-click `launcher.pyw`. It starts ComfyUI and the studio, opens the window, and stops
what it started when you close it.

## Test it

```
pip install pytest
python -m pytest
```

The tests do not need ComfyUI or a graphics card.
