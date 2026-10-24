"""Decode glyph IDs in the CK2 Chinese mod's legacy localization encoding."""


def decode_glyph_tokens(data: bytes) -> list[int]:
    glyph_ids: list[int] = []
    index = 0
    while index < len(data):
        marker = data[index]
        if 0x10 <= marker <= 0x13:
            if index + 2 >= len(data):
                raise ValueError("truncated glyph token")
            value = int.from_bytes(data[index + 1 : index + 3], "little")
            mode = marker - 0x10
            # The marker's mode bits encode a bank offset and a low-value adjustment.
            high_offset = 0x900 if mode & 0x2 else 0
            low_offset = 0x0F if mode & 0x1 else 0
            glyph_id = value + high_offset - low_offset
            if not 0 <= glyph_id <= 0xFFFF:
                raise ValueError(f"glyph ID outside BMP: {glyph_id}")
            glyph_ids.append(glyph_id)
            index += 3
        else:
            glyph_ids.append(marker)
            index += 1
    return glyph_ids
