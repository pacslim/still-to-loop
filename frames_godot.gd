extends SceneTree
# Still to Loop: Godot 4 headless image decoder (called by make_apng.py).
# Godot only does what it is fast at: decode (png/jpg/webp), resize, build the mask.
# Frame making and PNG writing happen in Python with C-speed byte operations.
# Usage: godot --headless -s frames_godot.gd -- <list_file> <out_dir> <width> <mask_spec> <feather_px>
#   list_file : text file, one image path per line; line 1 = the still (base) image
#   mask_spec : full                 -> whole picture crossfades
#               rects:x,y,w,h;...    -> only these areas move (0-1 fractions of width/height)
#               auto:N               -> areas where keyframes differ from the base by > N (0-255)
#               <image path>         -> painted mask, white = moves, black = still
# Writes key_NN.rgba (raw RGBA8), mask.raw (raw L8), mask.png, sheet.png, info.json

const L8 := Image.FORMAT_L8
const RGBA := Image.FORMAT_RGBA8

func _build_mask(spec: String, imgs: Array[Image], w: int, h: int, feather: int) -> PackedByteArray:
	var m := PackedByteArray()
	m.resize(w * h)
	m.fill(0)
	if spec == "full":
		m.fill(255)
		return m
	if spec.begins_with("rects:"):
		var canvas := Image.create(w, h, false, L8)
		for r in spec.substr(6).split(";", false):
			var v := r.split(",")
			var x0 := clampi(int(float(v[0]) * w), 0, w)
			var y0 := clampi(int(float(v[1]) * h), 0, h)
			var x1 := clampi(x0 + int(float(v[2]) * w), 0, w)
			var y1 := clampi(y0 + int(float(v[3]) * h), 0, h)
			if x1 > x0 and y1 > y0:
				canvas.fill_rect(Rect2i(x0, y0, x1 - x0, y1 - y0), Color(1, 1, 1))
		m = canvas.get_data()
	elif spec.begins_with("auto:"):
		var th := int(spec.substr(5)) * 3
		var base := imgs[0].get_data()
		for k in range(1, imgs.size()):
			var d := imgs[k].get_data()
			for i in range(w * h):
				var j := i * 4
				if absi(d[j] - base[j]) + absi(d[j + 1] - base[j + 1]) + absi(d[j + 2] - base[j + 2]) > th:
					m[i] = 255
	else:
		var mi := Image.load_from_file(spec)
		if mi == null or mi.is_empty():
			push_error("cannot load mask " + spec)
			return m
		mi.resize(w, h, Image.INTERPOLATE_BILINEAR)
		mi.convert(L8)
		m = mi.get_data()
	if feather > 0:
		# cheap blur: shrink then grow; Python keeps the hard core (max) so only the edge softens
		var soft := Image.create_from_data(w, h, false, L8, m)
		soft.resize(maxi(1, w / feather), maxi(1, h / feather), Image.INTERPOLATE_BILINEAR)
		soft.resize(w, h, Image.INTERPOLATE_CUBIC)
		var f := FileAccess.open(OS.get_cmdline_user_args()[1].path_join("mask_soft.raw"), FileAccess.WRITE)
		f.store_buffer(soft.get_data())
		f.close()
	return m

func _init() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() < 5:
		push_error("args: list_file out_dir width mask_spec feather_px")
		quit(2)
		return
	var paths := FileAccess.get_file_as_string(a[0]).strip_edges().split("\n", false)
	var out_dir: String = a[1]
	var width: int = int(a[2])
	var spec: String = a[3]
	var feather: int = int(a[4])
	DirAccess.make_dir_recursive_absolute(out_dir)
	var imgs: Array[Image] = []
	for p in paths:
		var img := Image.load_from_file(p.strip_edges())
		if img == null or img.is_empty():
			push_error("cannot load " + p)
			quit(1)
			return
		var hh := int(round(float(img.get_height()) * width / img.get_width()))
		img.resize(width, hh, Image.INTERPOLATE_LANCZOS)
		img.convert(RGBA)
		imgs.append(img)
	var w := imgs[0].get_width()
	var h := imgs[0].get_height()
	for i in range(imgs.size()):
		if imgs[i].get_height() != h:
			imgs[i].resize(w, h, Image.INTERPOLATE_LANCZOS)
		var f := FileAccess.open(out_dir.path_join("key_%02d.rgba" % i), FileAccess.WRITE)
		f.store_buffer(imgs[i].get_data())
		f.close()
	var mask := _build_mask(spec, imgs, w, h, feather)
	var fm := FileAccess.open(out_dir.path_join("mask.raw"), FileAccess.WRITE)
	fm.store_buffer(mask)
	fm.close()
	var count := imgs.size()
	var sheet := Image.create(w * count, h, false, RGBA)
	for i in range(count):
		sheet.blit_rect(imgs[i], Rect2i(0, 0, w, h), Vector2i(i * w, 0))
	sheet.convert(Image.FORMAT_RGB8)
	sheet.save_png(out_dir.path_join("sheet.png"))
	var info := {"w": w, "h": h, "keyframes": count, "mask": spec, "feather": feather}
	var fi := FileAccess.open(out_dir.path_join("info.json"), FileAccess.WRITE)
	fi.store_string(JSON.stringify(info))
	fi.close()
	print("decoded %d keyframes %dx%d" % [count, w, h])
	quit(0)
