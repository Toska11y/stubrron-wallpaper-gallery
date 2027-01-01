"""Create isolated UI test images. Never populates the user's wallpaper folder."""
from pathlib import Path
import json
import shutil

from PIL import Image, ImageDraw


def create_fixture(target: Path, assets: Path):
    target.mkdir(parents=True, exist_ok=True)
    source = assets / 'rem-pool-wide.png'
    shutil.copy2(source, target / '蕾姆·夏日来信.png')
    samples = [
        ('薄荷山野', (1920, 1080), (170, 217, 207), (236, 236, 201), '自然'),
        ('暮色与远山', (2560, 1440), (159, 169, 210), (250, 199, 195), '暮色'),
        ('月亮落在海面', (1920, 1080), (30, 61, 94), (130, 174, 194), '夜色'),
        ('粉色星球', (1080, 1920), (234, 202, 222), (191, 200, 232), '竖屏'),
        ('晴空·超宽屏', (2520, 1080), (131, 196, 228), (221, 234, 237), '超宽屏'),
        ('暮色与远山·另一版本', (1920, 1080), (149, 159, 208), (238, 183, 176), '暮色'),
    ]
    for index, (name, size, top, bottom, tag) in enumerate(samples):
        width, height = size
        image = Image.new('RGB', size)
        draw = ImageDraw.Draw(image)
        for y in range(height):
            progress = y / max(1, height - 1)
            color = tuple(int(a + (b-a)*progress) for a, b in zip(top, bottom))
            draw.line((0, y, width, y), fill=color)
        radius = int(min(size) * .115)
        cx, cy = int(width * .69), int(height * .31)
        draw.ellipse((cx-radius, cy-radius, cx+radius, cy+radius), fill=(252, 243, 218))
        for layer in range(3):
            baseline = int(height*(.65+layer*.1))
            color = tuple(max(0, int(c*(.72-layer*.13))) for c in top)
            points = [(0, height), (0, baseline), (int(width*.18), baseline-int(height*.08)),
                      (int(width*.39), baseline+int(height*.06)), (int(width*.66), baseline-int(height*.09)),
                      (width, baseline+int(height*.01)), (width, height)]
            draw.polygon(points, fill=color)
        path = target / f'{name}.png'
        image.save(path)
        sidecar = {'title': name, 'tags': [tag, '界面测试示例'], 'notes': '仅用于开发界面验证的合成测试图。'}
        if '暮色' in name:
            sidecar.update(group='test-dusk', version_label='版本 B' if index == 5 else '版本 A')
        Path(str(path)+'.json').write_text(json.dumps(sidecar, ensure_ascii=False), encoding='utf-8')
    Path(str(target / '蕾姆·夏日来信.png')+'.json').write_text(json.dumps({
        'title': '蕾姆 · 夏日来信', 'tags': ['蕾姆', '夏日'],
        'notes': '原工作台授权参考素材，仅作为隔离测试图库的界面示例。'
    }, ensure_ascii=False), encoding='utf-8')
    return target


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    print(create_fixture(root / 'output' / 'visual-fixture' / 'images', root / 'web' / 'assets'))
