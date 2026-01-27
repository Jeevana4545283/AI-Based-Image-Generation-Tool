# ghibli_converter.py
import os
import torch
from diffusers import ControlNetModel, StableDiffusionXLControlNetImg2ImgPipeline
from PIL import Image
import numpy as np
import cv2
import logging

os.environ["CUDA_VISIBLE_DEVICES"] = ""
torch.set_num_threads(min(4, os.cpu_count() or 1))
device = "cpu"

controlnet = None
pipe = None
try:
    controlnet = ControlNetModel.from_pretrained(
        "xinsir/anime-painter",
        torch_dtype=torch.float32
    ).to(device)
    pipe = StableDiffusionXLControlNetImg2ImgPipeline.from_pretrained(
        "John6666/studio-chatgpt-ghibli-illustrious-v10-sdxl",
        controlnet=controlnet,
        torch_dtype=torch.float32,
    ).to(device)
    try:
        pipe.enable_attention_slicing()
    except Exception:
        pass
    try:
        pipe.enable_model_cpu_offload()
    except Exception:
        pass
except Exception as e:
    logging.error(f"Failed to load AI Ghibli model: {e}")
    controlnet = None
    pipe = None

def make_canny_condition(image, target_short=256):
    org_size = image.size
    small = image.resize((target_short, target_short), Image.LANCZOS)
    arr = np.array(small.convert("RGB"))
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(gray, 100, 200)
    edges3 = np.stack([edges] * 3, axis=2)
    edges_img = Image.fromarray(edges3.astype(np.uint8))
    return edges_img.resize(org_size, Image.NEAREST)

def ai_ghibli_convert(input_image_pil, prompt="Studio Ghibli style landscape, soft pastel colors, painterly, cinematic lighting, dreamy"):
    if pipe is None:
        raise RuntimeError("Ghibli model failed to load or is not available.")
    negative_prompt = "longbody, lowres, bad anatomy, bad hands, missing fingers, extra digit, fewer digits, cropped, worst quality, low quality"
    control_image_canny = make_canny_condition(input_image_pil)
    generator = torch.Generator(device="cpu").manual_seed(7777777)
    with torch.no_grad():
        result = pipe(
            prompt=prompt,
            prompt2=prompt,
            negative_prompt=negative_prompt,
            image=input_image_pil,
            control_image=control_image_canny,
            num_inference_steps=30,
            strength=0.45,
            controlnet_conditioning_scale=0.35,
            guidance_scale=6.0,
            eta=1.0,
            generator=generator,
        )
    out_image = result.images[0]
    return out_image
