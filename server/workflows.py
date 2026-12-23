"""Builds ComfyUI API graphs (MOSS-Image, Wan video). Pure functions, no I/O."""
from .config import TMP_PREFIX

UNET = "moss_image_sft_int8_convrot.safetensors"
CLIP = "qwen3.5_9b_w4a8_gptq.safetensors"
VAE = "flux2-vae_small.safetensors"
LORA_4STEP = "moss_sft_4step_rank_64_lora_comfyui.safetensors"
LORA_EDIT = "moss_image_edit_lora_rank_64_bf16.safetensors"
SIGMAS_4STEP = "1.0, 0.91, 0.717, 0.024, 0.0"

# Prepended when the original photo is passed as a second reference.
REFERENCE_HINT = ("Image 1 is the photo to edit. Image 2 is the untouched original: "
                  "keep the identity, face and fine details of image 2. ")

WAN_UNET = "wan2.2_ti2v_5B_fp16.safetensors"
WAN_CLIP = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"
WAN_VAE = "wan2.2_vae.safetensors"
WAN_FPS = 24
# Official Wan negative prompt (from ComfyUI's own template).
WAN_NEGATIVE = "\u8272\u8c03\u8273\u4e3d\uff0c\u8fc7\u66dd\uff0c\u9759\u6001\uff0c\u7ec6\u8282\u6a21\u7cca\u4e0d\u6e05\uff0c\u5b57\u5e55\uff0c\u98ce\u683c\uff0c\u4f5c\u54c1\uff0c\u753b\u4f5c\uff0c\u753b\u9762\uff0c\u9759\u6b62\uff0c\u6574\u4f53\u53d1\u7070\uff0c\u6700\u5dee\u8d28\u91cf\uff0c\u4f4e\u8d28\u91cf\uff0cJPEG\u538b\u7f29\u6b8b\u7559\uff0c\u4e11\u964b\u7684\uff0c\u6b8b\u7f3a\u7684\uff0c\u591a\u4f59\u7684\u624b\u6307\uff0c\u753b\u5f97\u4e0d\u597d\u7684\u624b\u90e8\uff0c\u753b\u5f97\u4e0d\u597d\u7684\u8138\u90e8\uff0c\u7578\u5f62\u7684\uff0c\u6bc1\u5bb9\u7684\uff0c\u5f62\u6001\u7578\u5f62\u7684\u80a2\u4f53\uff0c\u624b\u6307\u878d\u5408\uff0c\u9759\u6b62\u4e0d\u52a8\u7684\u753b\u9762\uff0c\u6742\u4e71\u7684\u80cc\u666f\uff0c\u4e09\u6761\u817f\uff0c\u80cc\u666f\u4eba\u5f88\u591a\uff0c\u5012\u7740\u8d70"

# Sampling steps for the modes that run without the 4-step LoRA.
STEPS = {"balanced": 16, "quality": 25}

MODELS = {
    "fast": {"label": "Rapide", "detail": "4 steps, quelques secondes"},
    "balanced": {"label": "Équilibré", "detail": "16 steps, bon compromis"},
    "quality": {"label": "Qualité", "detail": "25 steps, plus fidèle au prompt"},
}


def _loaders(use_4step_lora: bool, use_edit_lora: bool) -> dict:
    g = {
        "20": {"class_type": "UNETLoader", "inputs": {"unet_name": UNET, "weight_dtype": "default"}},
        "22": {"class_type": "CLIPLoader", "inputs": {"clip_name": CLIP, "type": "moss_image", "device": "default"}},
        "23": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
    }
    model_ref = ["20", 0]
    if use_4step_lora:
        g["21"] = {"class_type": "LoraLoaderModelOnly",
                   "inputs": {"model": model_ref, "lora_name": LORA_4STEP, "strength_model": 1.0}}
        model_ref = ["21", 0]
    if use_edit_lora:
        g["24"] = {"class_type": "LoraLoaderModelOnly",
                   "inputs": {"model": model_ref, "lora_name": LORA_EDIT, "strength_model": 1.0}}
        model_ref = ["24", 0]
    g["_model"] = model_ref
    return g


def _finish(g: dict, samples_ref: list) -> dict:
    g["37"] = {"class_type": "VAEDecode", "inputs": {"samples": samples_ref, "vae": ["23", 0]}}
    # PreviewImage writes to ComfyUI's temp folder, never to output/ (see files.py for the privacy rule).
    g["40"] = {"class_type": "PreviewImage", "inputs": {"images": ["37", 0]}}
    return g


def text_to_image(mode: str, prompt: str, negative: str, width: int, height: int, seed: int) -> dict:
    fast = mode == "fast"
    g = _loaders(use_4step_lora=fast, use_edit_lora=False)
    model = g.pop("_model")
    g["30"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["22", 0], "text": prompt}}
    g["35"] = {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}}
    if fast:
        g["31"] = {"class_type": "BasicGuider", "inputs": {"model": model, "conditioning": ["30", 0]}}
        g["32"] = {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}}
        g["33"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}}
        g["34"] = {"class_type": "ManualSigmas", "inputs": {"sigmas": SIGMAS_4STEP}}
        g["36"] = {"class_type": "SamplerCustomAdvanced", "inputs": {
            "noise": ["32", 0], "guider": ["31", 0], "sampler": ["33", 0],
            "sigmas": ["34", 0], "latent_image": ["35", 0]}}
    else:
        g["31"] = {"class_type": "CLIPTextEncode", "inputs": {"clip": ["22", 0], "text": negative}}
        g["36"] = {"class_type": "KSampler", "inputs": {
            "model": model, "positive": ["30", 0], "negative": ["31", 0], "latent_image": ["35", 0],
            "seed": seed, "steps": STEPS[mode], "cfg": 2.5, "sampler_name": "er_sde",
            "scheduler": "simple", "denoise": 1.0}}
    return _finish(g, ["36", 0])


def edit_image(prompt: str, uploaded_name: str, seed: int, mode: str = "fast",
               reference_name: str | None = None) -> dict:
    """Photo edit with the official edit LoRA. fast = 4-step LoRA, CFG 1; balanced/quality = 16/25 steps, CFG 4."""
    fast = mode == "fast"
    g = _loaders(use_4step_lora=fast, use_edit_lora=True)
    model = g.pop("_model")
    g["1"] = {"class_type": "LoadImage", "inputs": {"image": uploaded_name}}
    g["2"] = {"class_type": "ImageScaleToTotalPixels", "inputs": {
        "image": ["1", 0], "upscale_method": "lanczos", "megapixels": 1.0, "resolution_steps": 16}}
    g["3"] = {"class_type": "GetImageSize", "inputs": {"image": ["2", 0]}}
    refs = [["2", 0]]
    if reference_name:
        g["4"] = {"class_type": "LoadImage", "inputs": {"image": reference_name}}
        g["5"] = {"class_type": "ImageScaleToTotalPixels", "inputs": {
            "image": ["4", 0], "upscale_method": "lanczos", "megapixels": 1.0, "resolution_steps": 16}}
        refs.append(["5", 0])
        prompt = REFERENCE_HINT + prompt
    g["30"] = _edit_conditioning(prompt, refs)
    g["35"] = {"class_type": "EmptyFlux2LatentImage", "inputs": {
        "width": ["3", 0], "height": ["3", 1], "batch_size": 1}}
    if fast:
        g["31"] = {"class_type": "BasicGuider", "inputs": {"model": model, "conditioning": ["30", 0]}}
        g["32"] = {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}}
        g["33"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}}
        g["34"] = {"class_type": "ManualSigmas", "inputs": {"sigmas": SIGMAS_4STEP}}
        g["36"] = {"class_type": "SamplerCustomAdvanced", "inputs": {
            "noise": ["32", 0], "guider": ["31", 0], "sampler": ["33", 0],
            "sigmas": ["34", 0], "latent_image": ["35", 0]}}
    else:
        g["31"] = _edit_conditioning("", refs)  # empty edit instruction as the negative
        g["36"] = {"class_type": "KSampler", "inputs": {
            "model": model, "positive": ["30", 0], "negative": ["31", 0], "latent_image": ["35", 0],
            "seed": seed, "steps": STEPS[mode], "cfg": 4.0, "sampler_name": "er_sde",
            "scheduler": "simple", "denoise": 1.0}}
    return _finish(g, ["36", 0])


def _edit_conditioning(prompt: str, refs: list) -> dict:
    images = {f"images.image_{i}": ref for i, ref in enumerate(refs)}
    return {"class_type": "TextEncodeMOSSImageEdit", "inputs": {
        "clip": ["22", 0], "prompt": prompt, "edit_format": "Moss-Image-Edit",
        "image_strength": 1.0, "vae": ["23", 0], **images}}


def image_to_video(prompt: str, negative: str, uploaded_name: str | None, width: int, height: int,
                   seconds: int, seed: int) -> dict:
    """Wan 2.2 5B (text or image to video), official settings: 20 steps, CFG 5, UniPC, shift 8, 24 fps."""
    g: dict = {
        "50": {"class_type": "UNETLoader", "inputs": {"unet_name": WAN_UNET, "weight_dtype": "default"}},
        "51": {"class_type": "CLIPLoader", "inputs": {"clip_name": WAN_CLIP, "type": "wan", "device": "default"}},
        "52": {"class_type": "VAELoader", "inputs": {"vae_name": WAN_VAE}},
        "53": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["50", 0], "shift": 8.0}},
        "54": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["51", 0], "text": prompt}},
        "55": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["51", 0], "text": negative or WAN_NEGATIVE}},
    }
    latent_inputs = {"vae": ["52", 0], "width": width, "height": height,
                     "length": seconds * WAN_FPS + 1, "batch_size": 1}
    if uploaded_name:
        g["1"] = {"class_type": "LoadImage", "inputs": {"image": uploaded_name}}
        g["2"] = {"class_type": "ImageScale", "inputs": {
            "image": ["1", 0], "upscale_method": "lanczos", "width": width, "height": height, "crop": "center"}}
        latent_inputs["start_image"] = ["2", 0]
    g["56"] = {"class_type": "Wan22ImageToVideoLatent", "inputs": latent_inputs}
    g["57"] = {"class_type": "KSampler", "inputs": {
        "model": ["53", 0], "positive": ["54", 0], "negative": ["55", 0], "latent_image": ["56", 0],
        "seed": seed, "steps": 20, "cfg": 5.0, "sampler_name": "uni_pc", "scheduler": "simple", "denoise": 1.0}}
    g["58"] = {"class_type": "VAEDecode", "inputs": {"samples": ["57", 0], "vae": ["52", 0]}}
    g["59"] = {"class_type": "CreateVideo", "inputs": {"images": ["58", 0], "fps": float(WAN_FPS)}}
    g["60"] = {"class_type": "SaveVideo", "inputs": {
        "video": ["59", 0], "filename_prefix": TMP_PREFIX + "video", "format": "auto", "codec": "auto"}}
    return g
