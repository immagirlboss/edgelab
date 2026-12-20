import numpy as np

def views(feed):
    name, tensor = next(iter(feed.items()))
    return [{name: np.ascontiguousarray(view)} for view in
            (tensor, tensor[:,:,:,::-1], tensor[:,:,::-1,:])]

import io
from PIL import Image, ImageOps
def prepare(raw):
    with Image.open(io.BytesIO(raw), formats=['JPEG','PNG']) as image:
        if image.width * image.height > 25_000_000:
            raise ValueError('Image too large')
        rgb = ImageOps.exif_transpose(image).convert('RGB')
        crop = ImageOps.fit(rgb, (256, 256)).crop((16, 16, 240, 240))
    x = (np.asarray(crop)/255 - [.485,.456,.406]) / [.229,.224,.225]
    return {'data': x.transpose(2,0,1)[None].astype('float32')}


