from qvisus.utils.formatting import mask_account_id


def safe_account_id(value: str, *, mask: bool = True) -> str:
    return mask_account_id(value) if mask else value

