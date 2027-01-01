"""Build the armed police rig, portrait and silhouette from the local posed GLB."""
from io import BytesIO
import json
from pathlib import Path
import struct

import fast_simplification
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull
from scipy.ndimage import distance_transform_edt
from squad_views import out, render, angles
from model_sources import SOLDIER

art = out.parents[1] / "toolkit-workspace/imports/wz8"
dest = Path("development/build/riot")
key = "SRIOT"


def source():
    b = (SOLDIER / "riot shield 3d model.glb").read_bytes()
    n = struct.unpack_from("<I", b, 12)[0]
    doc = json.loads(b[20:20+n])

    def chunk(index):
        block = doc["bufferViews"][index]
        off = 28+n+block.get("byteOffset", 0)
        return b[off:off+block["byteLength"]]

    v = np.frombuffer(chunk(3), "<f4").reshape(-1, 3)
    f = np.frombuffer(chunk(6), "<u4").reshape(-1, 3)
    uv = np.frombuffer(chunk(5), "<f4").reshape(-1, 2)
    tex = np.asarray(Image.open(BytesIO(chunk(0))).convert("RGB"))
    colors = tex[tuple((uv[:, ::-1]*4095).astype(int).T)]
    h, ids = np.unique(v, axis=0, return_inverse=True)
    ids = ids.ravel()
    g = ids[f]
    edges = coo_matrix((np.ones(g.size), (g.ravel(), g[:, [1, 2, 0]].ravel())), (len(h), len(h)))
    count, labels = connected_components(edges, directed=False)
    assert count == 2
    plate = labels[ids] == labels[h[:, 2].argmax()]
    return v, f, uv, tex, colors, plate


def bake(atlas, points, faces, colors, is_plate):
    # Reproject original colours onto front/back or six sides after simplification.
    # Each UV seam gets a gutter, without hundreds of thousands of source splits.
    p, inverse = np.unique(points, axis=0, return_inverse=True)
    g = inverse.ravel()[faces]
    v, f = fast_simplification.simplify(p, g, target_count=1300 if is_plate else 2800)
    normals = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]])
    uv = np.empty((len(f), 3, 2))
    major = np.abs(normals).argmax(1) if not is_plate else np.full(len(f), 2)
    for j in range(2 if is_plate else 6):
        i, sign = (2 if is_plate else j//2), (1 if j%2 == 0 else -1)
        a, b = [k for k in range(3) if k != i]
        w, h, x, y = (256, 512, 512+j*256, 512) if is_plate else (170, 256, j%3*170, j//3*256)
        scale = min((w-14)/np.ptp(points[:, a]), (h-14)/np.ptp(points[:, b]))
        center = (points.min(0)+points.max(0))*.5

        def project(q):
            return (q-center)[:, [a, b]]*[scale, -scale]+[w/2, h/2]

        pixels = project(points).astype(int)
        order = (points[:, i]*sign).argsort()
        ind = np.full((h, w), -1)
        ind[tuple(pixels[order, ::-1].T)] = order
        ix = distance_transform_edt(ind < 0, return_indices=True, return_distances=False)
        tile = Image.fromarray(colors[ind[tuple(ix)]])
        if is_plate and j == 0:
            brush = ImageDraw.Draw(tile)
            # Lettering is printed in the atlas, not attached as a second panel.
            font = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 47)
            brush.text((128, 221), "武 警", font=font, anchor="mm", fill=(193, 196, 177))
            for y0 in (261, 273):
                brush.rectangle((24, y0, 232, y0+5), (147, 152, 94))
            tile.save(dest/"front.png")
        atlas.paste(tile, (x, y))
        use = (major == i) & ((normals[:, i] >= 0) == (sign > 0))
        uv[use] = (project(v)[f[use]]+[x, y])/[2048, 1024]
    uv[:, :, 1] = 1-uv[:, :, 1]
    return v, f, uv


def views(name, v, f, uv, tex):
    data = dict(v=v[:, [2, 0, 1]], f=f, uv=uv)
    sheet = Image.new("RGB", (7*200, 2*210))
    overlap = []
    for i, angle in enumerate(angles):
        img, n = render(data, angle, 260, 260, tex)
        img.thumbnail((200, 200))
        sheet.paste(img, (200*(i%7), 210*(i//7)))
        overlap.append(n)
    sheet.save(dest/(name+".png"))
    print(name, len(f), np.ptp(v, axis=0), max(overlap))


def build():
    dest.mkdir(exist_ok=True, parents=True)
    v, f, u, tex, rgb, shield = source()
    raw_uv = u[f].copy()
    raw_uv[:, :, 1] = 1-raw_uv[:, :, 1]
    views("original", v[:, [2, 1, 0]]*[1, 1, -1], f, raw_uv, tex)
    # Use the original officer in the portrait, including the native viewport.
    raw = dict(v=v[:, [0, 2, 1]]*[1, -1, 1], f=f, uv=raw_uv)
    img, _ = render(raw, (0.44, -1, .12), 980, 1350, tex)
    img.crop((80, 0, 900, 420)).save(dest/"wujing.png")

    # Reuse the QCQ rig's jacket, trousers, gloves and arm weights. Remove the
    # old soldier's complete head and helmet, including the neck insert.
    base = np.load(out/"S15171.npz")
    mid = base["uv"].mean(1)
    tile = (mid[:, 0]*4).astype(int)+4*((1-mid[:, 1])*2).astype(int)
    keep = ~np.isin(tile, [0, 4, 5])
    used, remap = np.unique(base["f"][keep], return_inverse=True)
    parts = [(base["v"][used], remap.reshape(-1, 3), base["uv"][keep], base["weights"][used])]
    src = np.asarray(Image.open(out/"S15171.png").convert("RGB"))
    tint = np.clip(src.mean(2)[:, :, None]*[.44, .47, .50]+7, 0, 255).astype("uint8")
    tint[512:768, 1024:1280] = src[512:768, 1024:1280]
    atlas = Image.fromarray(tint)
    for plate in (True, False):
        mask = shield if plate else (~shield & (v[:, 1]>.869) & (v[:, 2]<.021))
        indices, fi = np.unique(f[mask[f].all(1)], return_inverse=True)
        points = v[indices].astype(float)
        if plate:
            # Principal axes unwind the shield's authored roll, pitch and yaw.
            axes = np.linalg.eigh(np.cov(points.T))[1][:, [1, 2, 0]]
            axes *= np.sign(axes.diagonal())
            assert np.linalg.det(axes) > .99
            points = points @ axes
            points -= (points.max(0)+points.min(0))/2
            size = np.ptp(points, axis=0)
            print("shield (m)", size*1.8)
            # Raster silhouette from the actual plate. The transparent viewing
            # slit follows the inset within the raised frame on the front.
            xy = points[:, :2]*[44*6/size[1], -44*6/size[1]]+[396, 150]
            sprite = Image.new("L", (792, 300))
            pen = ImageDraw.Draw(sprite)
            for tri in xy[fi.reshape(-1, 3)]:
                pen.polygon(tri.ravel().tolist(), 255)
            sprite.resize((132, 50), Image.Resampling.LANCZOS).save(dest/"shield.png")
        p, faces, uv = bake(atlas, points, fi.reshape(-1, 3), rgb[indices], plate)
        if plate:
            # Keep the plate upright relative to the QCQ's bore. A wrist
            # weight would roll it when the marine grips the fore-end.
            frame = np.array([[0, -1, 0], [.919, 0, -.395], [.395, 0, .919]])
            pos = (p*3.87+[.56, -.54, .52]) @ frame + [.39, 3.011, 1.77]
            anchor = 21
            # Rigid support under the fore-end. Join the back of the plate
            # below the viewport without crossing the barrel.
            for center, extent in [((.16,-.12,.32),(.20,.035,.045)),
                                   ((.33,-.12,.42),(.03,.038,.13))]:
                q = (np.indices((2,2,2)).reshape(3,-1).T*2-1)*extent+center
                pts = q @ frame + [.39, 3.011, 1.77]
                tri = ConvexHull(pts).simplices.copy()
                for face in tri:
                    a,b,c = pts[face]
                    if np.cross(b-a,c-a) @ (a-pts.mean(0)) < 0:
                        face[:] = face[::-1]
                tile = np.tile([[.77,.02],[.78,.02],[.78,.03]], (len(tri),1,1))
                parts.append((pts,tri,tile,np.eye(41)[[anchor]*8]))
        else:
            pos = (p-[ -.04, 1, -.062])[:, [2, 1, 0]]*[4.28, 4.28, -4.28]+[.02, 3.88, 0]
            anchor = 6
        parts.append((pos, faces, uv, np.eye(41)[[anchor]*len(pos)]))
    pos, faces, uv, weights = zip(*parts)
    f = np.vstack([t+b for t, b in zip(faces, np.cumsum([0]+list(map(len, pos))))])
    _, unique = np.unique(np.sort(f, 1), axis=0, return_index=True)
    print("removed duplicate triangles", len(f)-len(unique))
    f, uv = f[unique], np.vstack(uv)[unique]
    path = out/(key+".npz")
    np.savez(path, v=np.vstack(pos), f=f, uv=uv, weights=np.vstack(weights))
    atlas.save(out/(key+".png"))
    atlas.save(art/(key+"_paint.png"))
    views("assembled", np.vstack(pos), f, uv, np.asarray(atlas))


if __name__ == "__main__":
    build()
