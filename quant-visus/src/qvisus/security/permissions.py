from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DisplayPermissions:
    mask_account_ids: bool = True
    allow_export: bool = True

