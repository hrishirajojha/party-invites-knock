import asyncio, base64, os, sys, time, uuid, io
sys.path.insert(0, "/app/backend")
from emergentintegrations.llm.chat import LlmChat, UserMessage
from PIL import Image
P = "A flat vector party invitation background: a big red disco ball top right, gold confetti, dark burgundy ground, a plain cream title band across the middle. No letters."
async def one(model, cfg):
    chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=str(uuid.uuid4()), system_message="You return only an image.").with_model("gemini", model).with_params(modalities=["image", "text"], image_config=cfg)
    t = time.monotonic()
    try:
        _, imgs = await chat.send_message_multimodal_response(UserMessage(text=P))
        im = Image.open(io.BytesIO(base64.b64decode(imgs[0]["data"])))
        print(model, cfg, round(time.monotonic() - t, 1), "s", im.size)
    except Exception as e:
        print(model, cfg, "ERR", str(e)[:150], round(time.monotonic() - t, 1))
async def main():
    await asyncio.gather(
        one("gemini-3-pro-image-preview", {"aspect_ratio": "9:16"}),
        one("gemini-3-pro-image-preview", {"aspect_ratio": "9:16", "image_size": "2K"}),
        one("gemini-3.1-flash-image-preview", {"aspect_ratio": "9:16", "image_size": "512"}),
        one("gemini-3.1-flash-image-preview", {"aspect_ratio": "9:16"}),
    )
asyncio.run(main())
