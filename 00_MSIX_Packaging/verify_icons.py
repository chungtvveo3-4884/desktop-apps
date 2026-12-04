import os, glob
from PIL import Image

base = os.path.expanduser('~/workspace/your_files/TrienKhai_Vong11')
bgs = {}
ok = True
for d in sorted(glob.glob(base + '/*/Assets')):
    app = os.path.basename(os.path.dirname(d))
    for name, size in [('StoreLogo.png', 50), ('Square150x150Logo.png', 150), ('Square44x44Logo.png', 44)]:
        p = os.path.join(d, name)
        im = Image.open(p)
        assert im.size == (size, size), (p, im.size)
        colors = im.convert('RGB').getcolors(maxcolors=1000000)
        n = len(colors) if colors else 0
        bg = max(colors, key=lambda c: c[0])[1] if colors else None
        if name == 'Square150x150Logo.png':
            bgs[app] = bg
            status = 'OK' if n > 20 else 'FAIL-SOLID'
            print(app, '150px distinct=%d bg=%s %s' % (n, bg, status))
            if n <= 20:
                ok = False
print('apps:', len(bgs), 'unique bgs:', len(set(bgs.values())))
print('ALL-OK' if ok and len(set(bgs.values())) == len(bgs) else 'CHECK-NEEDED')
