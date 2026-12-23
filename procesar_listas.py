import urllib.request
import re
import time
from concurrent.futures import ThreadPoolExecutor

URLS = [
    "https://raw.githubusercontent.com/JMigue85/IPTV-SV/refs/heads/main/IPTVSV.m3u",
    "https://iptv-org.github.io/iptv/languages/spa.m3u",
    "https://www.tdtchannels.com/lists/tv.m3u8",
    "https://www.m3u.cl/lista/total.m3u"
]

PAISES = {
    "ecuador": "Ecuador", "ec": "Ecuador",
    "argentina": "Argentina", "ar": "Argentina",
    "bolivia": "Bolivia", "bo": "Bolivia",
    "brasil": "Brasil", "brazil": "Brasil", "br": "Brasil",
    "chile": "Chile", "cl": "Chile",
    "colombia": "Colombia", "co": "Colombia",
    "costa rica": "Costa Rica", "cr": "Costa Rica",
    "cuba": "Cuba", "cu": "Cuba",
    "el salvador": "El Salvador", "sv": "El Salvador",
    "españa": "España", "spain": "España", "es": "España",
    "estados unidos": "Estados Unidos", "usa": "Estados Unidos", "us": "Estados Unidos",
    "guatemala": "Guatemala", "gt": "Guatemala",
    "honduras": "Honduras", "hn": "Honduras",
    "mexico": "México", "méxico": "México", "mx": "México",
    "nicaragua": "Nicaragua", "ni": "Nicaragua",
    "panama": "Panamá", "panamá": "Panamá", "pa": "Panamá",
    "paraguay": "Paraguay", "py": "Paraguay",
    "peru": "Perú", "perú": "Perú", "pe": "Perú",
    "puerto rico": "Puerto Rico", "pr": "Puerto Rico",
    "republica dominicana": "República Dominicana", "dominicana": "República Dominicana", "do": "República Dominicana",
    "uruguay": "Uruguay", "uy": "Uruguay",
    "venezuela": "Venezuela", "ve": "Venezuela"
}

MARCAS_Y_TEMATICAS = {
    "hbo": "HBO / Max", "max": "HBO / Max",
    "disney": "Disney", "star": "Star / Fox", "fox": "Star / Fox",
    "espn": "ESPN", "tnt": "TNT", "warner": "Warner",
    "discovery": "Discovery", "sony": "Sony", "universal": "Universal",
    "paramount": "Paramount", "pluto": "Pluto TV", "vix": "ViX",
    "music": "Música", "musica": "Música", "música": "Música", "musical": "Música", "mtv": "Música",
    "deporte": "Deportes", "sport": "Deportes", "futbol": "Deportes", "fútbol": "Deportes",
    "cine": "Cine y Series", "pelicula": "Cine y Series", "película": "Cine y Series", "movie": "Cine y Series", "series": "Cine y Series",
    "noticia": "Noticias", "news": "Noticias", "info": "Noticias",
    "infantil": "Infantil", "kids": "Infantil", "niños": "Infantil", "cartoon": "Infantil",
    "cultura": "Cultura y Documentales", "documental": "Cultura y Documentales", "history": "Cultura y Documentales", "natgeo": "Cultura y Documentales",
    "24/7": "Canales 24/7", "247": "Canales 24/7",
    "religio": "Religión", "cristian": "Religión"
}

def limpiar_nombre(nombre):
    n = re.sub(r'\[.*?\]|\(.*?\)', '', nombre)
    n = re.sub(r'\b(hd|fhd|sd|uhd|4k|1080p|720p|480p|hq|tv|live|en vivo|geo)\b', '', n, flags=re.IGNORECASE)
    n = re.sub(r'[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑ\s]', '', n)
    return ' '.join(n.split()).lower()

def normalizar_grupo(grupo_orig, nombre_canal, fuente_url):
    texto_busqueda = f"{grupo_orig} {nombre_canal}".lower()
    if "tdtchannels" in fuente_url:
        return "España"
    if "m3u.cl" in fuente_url and ("chile" in texto_busqueda or not grupo_orig):
        return "Chile"
    
    # 1. Prioridad Países
    for clave, pais in PAISES.items():
        if re.search(r'\b' + re.escape(clave) + r'\b', texto_busqueda):
            return pais
            
    # 2. Prioridad Marcas y Temáticas unificadas
    for clave, categoria in MARCAS_Y_TEMATICAS.items():
        if clave in texto_busqueda:
            return categoria
            
    g_limpio = re.sub(r'[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑ\s/]', '', grupo_orig).strip().title()
    return g_limpio if g_limpio else "General"

def probar_stream(canal):
    url = canal["url"]
    nombre_orig = canal["nombre"].lower()
    puntaje_calidad = 0
    if any(x in nombre_orig for x in ["1080", "fhd", "4k", "uhd"]): puntaje_calidad += 30
    elif "hd" in nombre_orig or "720" in nombre_orig: puntaje_calidad += 20
    
    inicio = time.time()
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=4) as resp:
            if resp.status == 200:
                latencia = time.time() - inicio
                # Menor latencia = mayor puntaje (máx 50 pts)
                puntaje_velocidad = max(0, 50 - (latencia * 15))
                canal["score"] = 100 + puntaje_calidad + puntaje_velocidad
                return canal
    except Exception:
        pass
    canal["score"] = puntaje_calidad
    return canal

def main():
    urls_vistas = set()
    canales_brutos = []

    for url in URLS:
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            contenido = urllib.request.urlopen(req, timeout=15).read().decode('utf-8', errors='ignore')
            lineas = contenido.splitlines()
            extinf_actual = ""
            for linea in lineas:
                linea = linea.strip()
                if linea.startswith("#EXTINF:"):
                    extinf_actual = linea
                elif linea.startswith("http") and extinf_actual:
                    if linea not in urls_vistas:
                        urls_vistas.add(linea)
                        match_grupo = re.search(r'group-title="([^"]*)"', extinf_actual)
                        grupo_raw = match_grupo.group(1) if match_grupo else ""
                        nombre_raw = extinf_actual.split(",")[-1].strip()
                        
                        canales_brutos.append({
                            "extinf": extinf_actual,
                            "url": linea,
                            "nombre": nombre_raw,
                            "nombre_clave": limpiar_nombre(nombre_raw),
                            "grupo": normalizar_grupo(grupo_raw, nombre_raw, url),
                            "score": 0
                        })
                    extinf_actual = ""
        except Exception as e:
            print(f"Error descargando {url}: {e}")

    # Agrupar por nombre clave para detectar duplicados de señal
    por_nombre = {}
    for c in canales_brutos:
        clave = c["nombre_clave"] if c["nombre_clave"] else c["url"]
        por_nombre.setdefault(clave, []).append(c)

    canales_finales = []
    a_probar = []

    for clave, lista_duplicados in por_nombre.items():
        if len(lista_duplicados) == 1:
            canales_finales.append(lista_duplicados[0])
        else:
            # Limitar prueba a máximo 5 señales por canal para no exceder tiempo
            a_probar.extend(lista_duplicados[:5])

    # Probar estabilidad y velocidad en paralelo
    if a_probar:
        with ThreadPoolExecutor(max_workers=25) as executor:
            probados = list(executor.map(probar_stream, a_probar))
        
        reagrupados = {}
        for c in probados:
            reagrupados.setdefault(c["nombre_clave"], []).append(c)
            
        for clave, candidatos in reagrupados.items():
            mejor = max(candidatos, key=lambda x: x["score"])
            canales_finales.append(mejor)

    # Contar canales por grupo
    conteo_grupos = {}
    for c in canales_finales:
        g = c["grupo"]
        conteo_grupos[g] = conteo_grupos.get(g, 0) + 1

    # Regla: Mínimo 9 canales por grupo (excepto Ecuador) y máximo 100 grupos
    grupos_validos = {g for g, count in conteo_grupos.items() if count >= 9 or g == "Ecuador"}
    
    # Si superan los 100 grupos, conservar Ecuador + los 98 grupos más grandes
    if len(grupos_validos) > 99:
        ordenados = sorted([g for g in grupos_validos if g != "Ecuador"], key=lambda x: conteo_grupos[x], reverse=True)
        grupos_validos = {"Ecuador"} | set(ordenados[:98])

    for c in canales_finales:
        if c["grupo"] not in grupos_validos:
            c["grupo"] = "General"

    # Ordenar: 1° Ecuador, luego alfabético, y al final General
    def orden_grupo(g):
        if g == "Ecuador": return (0, g)
        if g == "General": return (2, g)
        return (1, g)

    canales_finales.sort(key=lambda c: (orden_grupo(c["grupo"]), c["nombre"].lower()))

    with open("lista_unificada.m3u", "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for c in canales_finales:
            ext = c["extinf"]
            if 'group-title="' in ext:
                ext = re.sub(r'group-title="[^"]*"', f'group-title="{c["grupo"]}"', ext)
            else:
                ext = ext.replace("#EXTINF:-1", f'#EXTINF:-1 group-title="{c["grupo"]}"', 1)
            f.write(f"{ext}\n{c['url']}\n")

if __name__ == "__main__":
    main()
