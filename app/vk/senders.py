from vk_api.exceptions import ApiError
from vk_api.utils import get_random_id


def send_message(vk, peer_id: int, text: str, keyboard=None):
    params = {
        "peer_id": peer_id,
        "message": text,
        "random_id": get_random_id(),
    }

    if keyboard:
        params["keyboard"] = keyboard

    try:
        vk.messages.send(**params)

    except ApiError as e:
        if getattr(e, "code", None) == 912 and keyboard:
            params.pop("keyboard", None)
            vk.messages.send(**params)
            return

        raise