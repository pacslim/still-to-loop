# Tile several images into one contact sheet (headless Godot, no Pillow needed).
# Usage:
#   godot --headless -s contact_sheet.gd -- <out.jpg> <columns> <cell_width> <img1> <img2> ...
# Each image is scaled to cell_width (keeping its ratio) and placed in a grid; rows take the tallest cell.
extends SceneTree

func _init() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() < 4:
		printerr("usage: <out.jpg> <columns> <cell_width> <img...>")
		quit(1)
		return
	var out_path := a[0]
	var cols := int(a[1])
	var cw := int(a[2])
	var imgs: Array[Image] = []
	for i in range(3, a.size()):
		var im := Image.load_from_file(a[i])
		if im == null or im.is_empty():
			printerr("skip ", a[i])
			continue
		im.convert(Image.FORMAT_RGB8)
		im.resize(cw, int(round(cw * float(im.get_height()) / float(im.get_width()))), Image.INTERPOLATE_LANCZOS)
		imgs.append(im)
	if imgs.is_empty():
		quit(1)
		return
	var rows := int(ceil(imgs.size() / float(cols)))
	var row_h: Array[int] = []
	for r in rows:
		var hmax := 0
		for c in cols:
			var k := r * cols + c
			if k < imgs.size():
				hmax = max(hmax, imgs[k].get_height())
		row_h.append(hmax)
	var total_h := 0
	for h in row_h:
		total_h += h + 4
	var sheet := Image.create(cols * (cw + 4), total_h, false, Image.FORMAT_RGB8)
	sheet.fill(Color(0.1, 0.1, 0.1))
	var y := 0
	for r in rows:
		for c in cols:
			var k := r * cols + c
			if k < imgs.size():
				sheet.blit_rect(imgs[k], Rect2i(0, 0, imgs[k].get_width(), imgs[k].get_height()), Vector2i(c * (cw + 4), y))
		y += row_h[r] + 4
	var err := sheet.save_jpg(out_path, 0.85) if out_path.to_lower().ends_with(".jpg") else sheet.save_png(out_path)
	print("saved ", out_path, " ", sheet.get_width(), "x", sheet.get_height(), " from ", imgs.size(), " images err=", err)
	quit(err)
