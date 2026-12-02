"""Application icon, independent of UI toolkit."""
INK = "#0D2340"
SUN = "#FF7A2F"

def icono(tam=64):
    """Icono de Estudio como imagen PIL: arco del día y el sol sobre azul noche."""
    from PIL import Image, ImageDraw
    k = 4  # se dibuja grande y se reduce para suavizar bordes
    s = tam * k
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * .23), fill=INK)
    r = s * 20 / 64
    cx, cy = s / 2, s * 46 / 64
    d.arc((cx - r, cy - r, cx + r, cy + r), 180, 360, fill="#CFE6FF", width=int(s * 5 / 64))
    sx, sy, sr = s * 46.1 / 64, s * 31.9 / 64, s * 6.25 / 64
    d.ellipse((sx - sr - s * 1.75 / 64, sy - sr - s * 1.75 / 64, sx + sr + s * 1.75 / 64, sy + sr + s * 1.75 / 64), fill="#FFFFFF")
    d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=SUN)
    return img.resize((tam, tam), Image.LANCZOS)
