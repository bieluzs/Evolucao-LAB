import struct
from pathlib import Path

def create_ico():
    ico_path = Path(__file__).resolve().parent / "evolucao.ico"
    width, height = 32, 32
    
    pixels = bytearray()
    for y in range(height - 1, -1, -1):
        for x in range(width):
            dx = x - 15.5
            dy = y - 15.5
            
            if abs(dx) < 13 and abs(dy) < 13:
                is_tooth = (6 <= x <= 25) and (8 <= y <= 24) and not (10 <= x <= 22 and 18 <= y <= 24)
                if is_tooth:
                    pixels.extend(struct.pack('BBBB', 255, 255, 255, 255))
                else:
                    pixels.extend(struct.pack('BBBB', 129, 185, 16, 255))
            else:
                pixels.extend(struct.pack('BBBB', 0, 0, 0, 0))

    and_mask = bytearray(32 * 4)

    bi_size = 40
    bi_width = width
    bi_height = height * 2
    bi_planes = 1
    bi_bit_count = 32
    bi_compression = 0
    bi_size_image = len(pixels)
    bi_x_pels = 0
    bi_y_pels = 0
    bi_clr_used = 0
    bi_clr_import = 0

    bmp_header = struct.pack(
        '<IIIHHIIIIII',
        bi_size, bi_width, bi_height, bi_planes, bi_bit_count,
        bi_compression, bi_size_image, bi_x_pels, bi_y_pels, bi_clr_used, bi_clr_import
    )

    image_data = bmp_header + pixels + and_mask

    id_reserved = 0
    id_type = 1
    id_count = 1
    icondir = struct.pack('<HHH', id_reserved, id_type, id_count)

    b_width = width if width < 256 else 0
    b_height = height if height < 256 else 0
    b_color_count = 0
    b_reserved = 0
    b_planes = 1
    b_bit_count = 32
    b_bytes_in_res = len(image_data)
    b_image_offset = 6 + 16

    direntry = struct.pack(
        '<BBBBHHII',
        b_width, b_height, b_color_count, b_reserved,
        b_planes, b_bit_count, b_bytes_in_res, b_image_offset
    )

    ico_path.write_bytes(icondir + direntry + image_data)
    print("Successfully generated:", ico_path)

if __name__ == '__main__':
    create_ico()
