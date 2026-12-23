"""Animated 9:16 cover loop from one still: camera drift (zoom in/out + pan),
light pulse, and a real moving layer (rain | twinkle | motes). Seamless 6 s loop.
Usage: python make_cover.py in.webp out.mp4 --fx rain|twinkle|motes [--light 0.04]
Keeps an older out file as <name>_prev.mp4."""
import argparse, os, shutil, subprocess, imageio_ffmpeg
p = argparse.ArgumentParser(); p.add_argument("inp"); p.add_argument("out")
p.add_argument("--fx", default="rain"); p.add_argument("--light", type=float, default=0.04)
p.add_argument("--keep", default="0.5,0.5,0.28,0.40", help="ellipse cx,cy,rx,ry kept still (face/body)")
p.add_argument("--ymax", type=float, default=1.0, help="fx only above this height fraction")
p.add_argument("--breath", default="", help="torso ellipse cx,cy,rx,ry: slow breathing rise")
p.add_argument("--glow", default="", help="x,y,r local warm light pulse (brightness, masked)")
a = p.parse_args()
FF = imageio_ffmpeg.get_ffmpeg_exe(); W, H, N, FPS = 720, 1280, 96, 24
if os.path.exists(a.out): shutil.copy(a.out, a.out.replace(".mp4", "_prev.mp4"))
cam = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},"
       f"eq=brightness='{a.light}*sin(2*PI*t/4)':eval=frame")  # camera still
if a.fx == "rain":   # stretched noise = streaks, scrolled down = falling rain
    layer = (f"color=black:s={W}x{H//16}:r={FPS},format=gray,geq=lum='if(lt(random(1),0.012),200,0)',trim=end_frame=1,loop=-1:1:0,"
             f"scale={W}:{H}:flags=bilinear,"
             f"scroll=v=-{1/ N * 6}:h=0.003,boxblur=1:1,format=gray")
    mode = "screen"
elif a.fx == "twinkle":  # fixed points, each blinking on its own phase = city lights
    layer = (f"color=black:s={W//3}x{H//3}:r={FPS},format=gray,geq=lum='if(lt(random(1),0.01),255,0)',"
             f"trim=end_frame=1,loop=-1:1:0,geq=lum='p(X,Y)*(0.5+0.5*sin(2*PI*(T/2+mod(X*7+Y*13,10)/10)))',"
             f"scale={W}:{H}:flags=bicubic,boxblur=2:1,eq=contrast=2.5,format=gray")
    mode = "screen"
else:  # motes: soft glowing dust drifting up
    layer = (f"color=black:s={W//8}x{H//8}:r={FPS},format=gray,geq=lum='if(lt(random(1),0.006),255,0)',trim=end_frame=1,loop=-1:1:0,scale={W}:{H}:flags=bicubic,boxblur=3:1,eq=brightness=0.1:contrast=2,"
             f"scroll=v={1/N * 2}:h=0.0015,eq=gamma=1.5,format=gray")
    mode = "screen"
cx,cy,rx,ry=[float(v) for v in a.keep.split(",")]
mask=(f"color=black:s={W}x{H}:r={FPS},format=gray,geq=lum='255*lt(Y/H,{a.ymax})*clip((hypot((X/W-{cx})/{rx},(Y/H-{cy})/{ry})-1)*3,0,1)',trim=end_frame=1,loop=-1:1:0")
pre = f"[0:v]{cam},format=rgb24,format=gbrp[c0];"; last = "c0"
if a.breath:  # real body motion: chest rises/falls 4 s cycle, bottom-anchored, soft-masked
    bx,by,bw,bh=[float(v) for v in a.breath.split(",")]
    pre += (f"[{last}]split[bb][bs];[bs]scale=w={W}:h='{H}*(1+0.010*sin(2*PI*t/4))':eval=frame,format=gbrp,crop={W}:{H}:0:ih-{H},setsar=1[bz];"
            f"color=black:s={W}x{H}:r={FPS},format=gray,geq=lum='255*clip((1-hypot((X/W-{bx})/{bw},(Y/H-{by})/{bh}))*3,0,1)',trim=end_frame=1,loop=-1:1:0,format=gbrp[bm];"
            f"[bb][bz][bm]maskedmerge[c1];"); last = "c1"
if a.glow:  # local light: warm brightness pulse in one spot (lamp / window light on skin)
    gx,gy,gr=[float(v) for v in a.glow.split(",")]
    pre += (f"[{last}]split[gb][gs];[gs]eq=brightness=0.12:saturation=1.1,colorbalance=rm=0.08:bm=-0.06[gz];"
            f"color=black:s={W//4}x{H//4}:r={FPS},format=gray,geq=lum='255*(0.35+0.65*(0.5+0.5*sin(2*PI*T/3)))*exp(-pow(hypot(X/W-{gx},(Y/H-{gy})*{H/W}),2)/{gr*gr})',scale={W}:{H},format=gbrp[gm];"
            f"[gb][gz][gm]maskedmerge[c2];"); last = "c2"
fc = (f"{pre}[{last}]format=gbrp[b];{layer},format=gray[l0];{mask}[m];[l0][m]blend=all_mode=multiply,format=gbrp,lutrgb=r=val*0.9:g=val*0.95:b=val[l];"
      f"[b][l]blend=all_mode={mode}:all_opacity=0.55,format=yuv420p,trim=end_frame={N}")
subprocess.run([FF, "-v", "error", "-y", "-loop", "1", "-i", a.inp, "-filter_complex", fc,
                "-frames:v", str(N), "-c:v", "libx264", "-crf", "20", "-preset", "slow",
                "-movflags", "+faststart", "-an", a.out], check=True)
print(a.out, os.path.getsize(a.out) // 1024, "KB")
