import os
import time
import shutil
import json
import sys
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select
from selenium.common.exceptions import TimeoutException, WebDriverException
import undetected_chromedriver as uc

# ══════════════════════════════════════════════════════════════════════════════
#  PALETA ANSI — colores para la consola
# ══════════════════════════════════════════════════════════════════════════════

class C:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"

    # Colores principales
    CYAN    = "\033[96m"
    BLUE    = "\033[94m"
    GREEN   = "\033[92m"
    YELLOW  = "\033[93m"
    RED     = "\033[91m"
    MAGENTA = "\033[95m"
    WHITE   = "\033[97m"
    GRAY    = "\033[90m"

    # Fondos
    BG_BLUE  = "\033[44m"
    BG_CYAN  = "\033[46m"

    @staticmethod
    def ok(msg):      return f"{C.GREEN}✓{C.RESET} {msg}"
    @staticmethod
    def warn(msg):    return f"{C.YELLOW}⚠{C.RESET}  {msg}"
    @staticmethod
    def err(msg):     return f"{C.RED}✗{C.RESET} {msg}"
    @staticmethod
    def info(msg):    return f"{C.CYAN}›{C.RESET} {msg}"
    @staticmethod
    def skip(msg):    return f"{C.GRAY}–{C.RESET} {msg}"
    @staticmethod
    def dl(msg):      return f"{C.BLUE}↓{C.RESET} {msg}"


# ══════════════════════════════════════════════════════════════════════════════
#  BANNER Y UI DE CONSOLA
# ══════════════════════════════════════════════════════════════════════════════

def banner():
    os.system("cls" if os.name == "nt" else "clear")
    w = 68
    linea = f"{C.CYAN}{'━' * w}{C.RESET}"
    print()
    print(linea)
    print(f"{C.CYAN}┃{C.RESET}" + " " * (w - 2) + f"{C.CYAN}┃{C.RESET}")
    titulo = "SENAMHI  ·  Extractor de Datos Hidrometeorológicos"
    pad = (w - 2 - len(titulo)) // 2
    print(f"{C.CYAN}┃{C.RESET}" + " " * pad + f"{C.BOLD}{C.WHITE}{titulo}{C.RESET}" + " " * (w - 2 - pad - len(titulo)) + f"{C.CYAN}┃{C.RESET}")
    sub = "Perú — 24 Departamentos  ·  Todos los tipos de estación"
    pad2 = (w - 2 - len(sub)) // 2
    print(f"{C.CYAN}┃{C.RESET}" + " " * pad2 + f"{C.DIM}{C.GRAY}{sub}{C.RESET}" + " " * (w - 2 - pad2 - len(sub)) + f"{C.CYAN}┃{C.RESET}")
    print(f"{C.CYAN}┃{C.RESET}" + " " * (w - 2) + f"{C.CYAN}┃{C.RESET}")
    print(linea)
    print()

def seccion(titulo: str, icono: str = "◆"):
    w = 68
    print()
    print(f"  {C.CYAN}{icono}{C.RESET}  {C.BOLD}{C.WHITE}{titulo}{C.RESET}")
    print(f"  {C.GRAY}{'─' * (w - 4)}{C.RESET}")

def progreso_barra(actual: int, total: int, ancho: int = 30) -> str:
    pct = actual / total if total else 0
    lleno = int(ancho * pct)
    barra = f"{C.CYAN}{'█' * lleno}{C.GRAY}{'░' * (ancho - lleno)}{C.RESET}"
    return f"[{barra}] {C.BOLD}{actual}/{total}{C.RESET} {C.DIM}({pct*100:.0f}%){C.RESET}"


# ══════════════════════════════════════════════════════════════════════════════
#  CONSTANTES
# ══════════════════════════════════════════════════════════════════════════════

TIPO_A_CARPETA = {
    ("CONVENCIONAL", "METEOROL"): "ESTACION METEOROLOGICA CONVENCIONAL",
    ("AUTOM",        "METEOROL"): "ESTACION METEOROLOGICA AUTOMATICA",
    ("CONVENCIONAL", "HIDROL")  : "ESTACION HIDROLOGICA CONVENCIONAL",
    ("AUTOM",        "HIDROL")  : "ESTACION HIDROLOGICA AUTOMATICA",
}

DEPARTAMENTOS = [
    "amazonas", "ancash", "apurimac", "arequipa", "ayacucho", "cajamarca",
    "cusco", "huancavelica", "huanuco", "ica", "junin", "la-libertad",
    "lambayeque", "lima", "loreto", "madre-de-dios", "moquegua", "pasco",
    "piura", "puno", "san-martin", "tacna", "tumbes", "ucayali",
]

INVENTARIO_FILE = "inventario_senamhi.json"


# ══════════════════════════════════════════════════════════════════════════════
#  UTILIDADES
# ══════════════════════════════════════════════════════════════════════════════

def resolver_tipo(txt: str) -> str:
    u = txt.upper()
    for (s, c), nombre in TIPO_A_CARPETA.items():
        if s in u and c in u:
            return nombre
    return "ESTACION DESCONOCIDA"

def limpiar_nombre(texto: str) -> str:
    v = "".join(c for c in texto if c.isalnum() or c in " -_()").strip()
    return " ".join(v.split())

def dep_display(dep_url: str) -> str:
    return dep_url.replace("-", " ").upper()

def icono_tipo(tipo: str) -> str:
    if "METEOROL" in tipo and "CONVENCIONAL" in tipo: return "🌡 "
    if "METEOROL" in tipo and "AUTOM"        in tipo: return "📡"
    if "HIDROL"   in tipo and "CONVENCIONAL" in tipo: return "🌊"
    if "HIDROL"   in tipo and "AUTOM"        in tipo: return "💧"
    return "📍"


# ══════════════════════════════════════════════════════════════════════════════
#  MENÚ INTERACTIVO — INVENTARIO
# ══════════════════════════════════════════════════════════════════════════════

def mostrar_inventario(inventario: dict):
    seccion("INVENTARIO COMPLETO DE ESTACIONES", "📋")
    total_est = sum(
        len(ests) for dep in inventario.values()
        for ests in dep.values()
    )
    print(f"  {C.BOLD}{C.WHITE}{len(inventario)}{C.RESET}{C.GRAY} departamentos  ·  "
          f"{C.BOLD}{C.WHITE}{total_est}{C.RESET}{C.GRAY} estaciones en total{C.RESET}")
    print()

    col_w = 30
    for i, (dep, tipos) in enumerate(sorted(inventario.items()), 1):
        total_dep = sum(len(e) for e in tipos.values())
        dep_str = dep_display(dep)
        print(f"  {C.GRAY}[{i:02d}]{C.RESET}  {C.BOLD}{C.CYAN}{dep_str:<26}{C.RESET}"
              f"  {C.GRAY}({C.RESET}{C.WHITE}{total_dep}{C.RESET}{C.GRAY} estaciones){C.RESET}")
        for tipo, estaciones in sorted(tipos.items()):
            ico = icono_tipo(tipo)
            print(f"         {C.DIM}{ico} {tipo}{C.RESET}")
            for est in sorted(estaciones):
                print(f"              {C.GRAY}·{C.RESET} {est}")
    print()
    print(f"  {C.GRAY}{'─' * 64}{C.RESET}")


def menu_seleccion(inventario: dict) -> list:
    seccion("SELECCIÓN DE DESCARGA", "🎯")
    deps_sorted = sorted(inventario.keys())

    print(f"  {C.BOLD}{C.WHITE}[{C.CYAN} 0 {C.WHITE}]{C.RESET}  {C.YELLOW}TODOS los departamentos{C.RESET}  {C.GRAY}(descarga completa){C.RESET}")
    print()
    for i, dep in enumerate(deps_sorted, 1):
        total = sum(len(e) for e in inventario[dep].values())
        print(f"  {C.BOLD}{C.WHITE}[{C.CYAN}{i:02d}{C.WHITE}]{C.RESET}  "
              f"{dep_display(dep):<28}  {C.GRAY}{total} estaciones{C.RESET}")

    print()
    while True:
        resp = input(f"  {C.CYAN}›{C.RESET} Número de departamento {C.GRAY}(0 = todos){C.RESET}: ").strip()
        if resp == "0":
            return [(dep, None, None) for dep in deps_sorted]
        try:
            idx = int(resp)
            if 1 <= idx <= len(deps_sorted):
                dep_elegido = deps_sorted[idx - 1]
                break
            print(f"  {C.warn(f'Escribe un número entre 0 y {len(deps_sorted)}.')}")
        except ValueError:
            print(f"  {C.warn('Entrada inválida — solo números.')}")

    # ── Sub-menú: estación específica o todo el dpto ──
    tipos = inventario[dep_elegido]
    todas = [(tipo, est)
             for tipo, ests in sorted(tipos.items())
             for est in sorted(ests)]

    print()
    seccion(f"ESTACIONES  ·  {dep_display(dep_elegido)}", "📍")
    print(f"  {C.BOLD}{C.WHITE}[{C.CYAN} 0 {C.WHITE}]{C.RESET}  {C.YELLOW}Todo el departamento{C.RESET}")
    print()
    for i, (tipo, est) in enumerate(todas, 1):
        ico = icono_tipo(tipo)
        print(f"  {C.BOLD}{C.WHITE}[{C.CYAN}{i:02d}{C.WHITE}]{C.RESET}  "
              f"{ico}  {est:<38}  {C.GRAY}{tipo}{C.RESET}")

    print()
    while True:
        resp2 = input(f"  {C.CYAN}›{C.RESET} Número de estación {C.GRAY}(0 = todas){C.RESET}: ").strip()
        if resp2 == "0":
            return [(dep_elegido, None, None)]
        try:
            idx2 = int(resp2)
            if 1 <= idx2 <= len(todas):
                tipo_sel, est_sel = todas[idx2 - 1]
                print(f"\n  {C.ok(f'{est_sel}  ·  {tipo_sel}')}")
                return [(dep_elegido, tipo_sel, est_sel)]
            print(f"  {C.warn(f'Escribe entre 0 y {len(todas)}.')}")
        except ValueError:
            print(f"  {C.warn('Entrada inválida.')}")


# ══════════════════════════════════════════════════════════════════════════════
#  SCRAPER
# ══════════════════════════════════════════════════════════════════════════════

class SenamhiScraper:
    def __init__(self, base_dir="estaciones_senamhi"):
        self.base_dir = base_dir
        self.temp_dir = os.path.abspath(
            os.path.join(os.path.dirname(os.path.abspath(base_dir)), "temp_downloads"))
        os.makedirs(self.base_dir, exist_ok=True)
        os.makedirs(self.temp_dir, exist_ok=True)

        options = uc.ChromeOptions()
        options.add_experimental_option("prefs", {
            "download.default_directory":                         self.temp_dir,
            "download.prompt_for_download":                       False,
            "download.directory_upgrade":                         True,
            "safebrowsing.enabled":                               True,
            "profile.default_content_settings.popups":           0,
            "profile.default_content_setting_values.automatic_downloads": 1,
        })
        print(f"\n  {C.info('Iniciando navegador Chrome...')}")
        self.driver = uc.Chrome(options=options, version_main=146)
        self.driver.execute_cdp_cmd("Browser.setDownloadBehavior", {
            "behavior": "allow", "downloadPath": self.temp_dir, "eventsEnabled": True
        })
        self.wait = WebDriverWait(self.driver, 45)
        print(f"  {C.ok('Navegador listo.')}\n")

    # ── Utilidades ────────────────────────────────────────────────────────────

    def limpiar_temp(self):
        for f in os.listdir(self.temp_dir):
            try: os.remove(os.path.join(self.temp_dir, f))
            except: pass

    def wait_for_download(self, timeout=10):
        for _ in range(timeout):
            time.sleep(1)
            v = [f for f in os.listdir(self.temp_dir)
                 if not f.endswith(".crdownload") and not f.endswith(".tmp")]
            if v:
                return os.path.join(self.temp_dir, v[0])
        return None

    # ── Navegación iframes ────────────────────────────────────────────────────

    def _ir_nivel1_mapa(self):
        self.driver.switch_to.default_content()
        f = self.wait.until(EC.presence_of_element_located(
            (By.XPATH, "//iframe[contains(@src,'mapa-estaciones')]")))
        self.driver.switch_to.frame(f)

    def _ir_nivel2_modal(self):
        popup = self.wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, ".leaflet-popup-content")))
        self.driver.switch_to.frame(popup.find_element(By.TAG_NAME, "iframe"))
        WebDriverWait(self.driver, 45).until(
            EC.presence_of_element_located((By.ID, "CBOFiltro")))

    def _ir_nivel3_tabla(self):
        sub = WebDriverWait(self.driver, 20).until(
            EC.presence_of_element_located((By.TAG_NAME, "iframe")))
        self.driver.switch_to.frame(sub)
        WebDriverWait(self.driver, 20).until(
            EC.presence_of_element_located((By.ID, "export2")))

    def _reconectar_completo(self):
        self.driver.switch_to.default_content()
        self._ir_nivel1_mapa()
        self._ir_nivel2_modal()
        self._ir_nivel3_tabla()
        time.sleep(1)

    def _forzar_cerrar_modal(self):
        try:
            btn = self.driver.find_element(By.CSS_SELECTOR, ".leaflet-popup-close-button")
            self.driver.execute_script("arguments[0].click();", btn)
            time.sleep(1)
        except: pass

    # ── Leer metadatos ────────────────────────────────────────────────────────

    def _leer_metadatos(self, dep_url: str):
        nombre = "DESCONOCIDA"
        tipo   = "ESTACION DESCONOCIDA"
        dep    = dep_url.upper()
        try:
            textos = self.driver.execute_script("""
                return Array.from(document.querySelectorAll('td, font, b, span, div, p'))
                    .map(el => el.textContent.trim().toUpperCase())
                    .filter(t => t.length > 0);
            """)
            textos.sort(key=len)
            for txt in textos:
                if "ESTACI" in txt and ":" in txt and nombre == "DESCONOCIDA":
                    cand = txt.split("CODIGO")[0].split(":", 1)[-1].replace('"','').strip()
                    if cand:
                        nombre = limpiar_nombre(cand)
                if tipo == "ESTACION DESCONOCIDA":
                    if ("CONVENCIONAL" in txt or "AUTOM" in txt) and \
                       ("METEOROL" in txt or "HIDROL" in txt):
                        tipo = resolver_tipo(txt)
            try:
                td = self.driver.find_element(By.XPATH,
                    "//td[.//div[contains(translate(text(),"
                    "'departamento','DEPARTAMENTO'),'DEPARTAMENTO')]"
                    "]/following-sibling::td[1]")
                dep = limpiar_nombre(td.text.strip().upper())
            except: pass
        except Exception as e:
            print(f"    {C.warn(f'Error metadatos: {e}')}")
        return nombre, tipo, dep

    def _leer_metadatos_popup(self, dep_url: str):
        nombre = "DESCONOCIDA"
        tipo   = "ESTACION DESCONOCIDA"
        try:
            popup = self.wait.until(EC.presence_of_element_located(
                (By.CSS_SELECTOR, ".leaflet-popup-content")))
            self.driver.switch_to.frame(popup.find_element(By.TAG_NAME, "iframe"))
            time.sleep(2)
            textos = self.driver.execute_script("""
                return Array.from(document.querySelectorAll('td, font, b, span, div, p'))
                    .map(el => el.textContent.trim().toUpperCase())
                    .filter(t => t.length > 0);
            """)
            textos.sort(key=len)
            for txt in textos:
                if "ESTACI" in txt and ":" in txt and nombre == "DESCONOCIDA":
                    cand = txt.split("CODIGO")[0].split(":", 1)[-1].replace('"','').strip()
                    if cand:
                        nombre = limpiar_nombre(cand)
                if tipo == "ESTACION DESCONOCIDA":
                    if ("CONVENCIONAL" in txt or "AUTOM" in txt) and \
                       ("METEOROL" in txt or "HIDROL" in txt):
                        tipo = resolver_tipo(txt)
            self.driver.switch_to.parent_frame()
        except Exception:
            try: self.driver.switch_to.parent_frame()
            except: pass
        return nombre, tipo

    # ── FASE 1: SONDEO ────────────────────────────────────────────────────────

    def sondear_inventario(self) -> dict:
        inventario = {}
        MARCADOR   = ".leaflet-marker-icon"

        seccion("FASE 1 — SONDEO DE ESTACIONES", "🔍")
        print(f"  {C.info('Recorriendo todos los departamentos sin descargar datos...')}\n")

        for dep_i, dep in enumerate(DEPARTAMENTOS, 1):
            dep_label = dep_display(dep)
            print(f"  {C.CYAN}[{dep_i:02d}/{len(DEPARTAMENTOS)}]{C.RESET}  "
                  f"{C.BOLD}{dep_label}{C.RESET}")
            inventario[dep] = {}

            try:
                self.driver.get(
                    f"https://www.senamhi.gob.pe/main.php?dp={dep}&p=estaciones")
                time.sleep(3)
                self._ir_nivel1_mapa()
            except Exception as e:
                print(f"         {C.err(f'Error cargando: {e}')}")
                continue

            try:
                self.wait.until(EC.presence_of_all_elements_located(
                    (By.CSS_SELECTOR, MARCADOR)))
                time.sleep(2)
                marcadores = self.driver.find_elements(By.CSS_SELECTOR, MARCADOR)
                total      = len(marcadores)
                print(f"         {C.ok(f'{total} estaciones encontradas')}")

                for idx in range(total):
                    try:
                        marcadores = self.driver.find_elements(By.CSS_SELECTOR, MARCADOR)
                        if idx >= len(marcadores): break

                        self.driver.execute_script("arguments[0].click();", marcadores[idx])
                        time.sleep(2)

                        nombre, tipo = self._leer_metadatos_popup(dep)

                        if tipo not in inventario[dep]:
                            inventario[dep][tipo] = []
                        if nombre not in inventario[dep][tipo]:
                            inventario[dep][tipo].append(nombre)

                        ico = icono_tipo(tipo)
                        bar = progreso_barra(idx + 1, total, 20)
                        print(f"         {bar}  {ico} {C.WHITE}{nombre}{C.RESET}", end="\r")

                        self._forzar_cerrar_modal()
                        self.driver.switch_to.default_content()
                        self._ir_nivel1_mapa()

                    except Exception as ex:
                        print(f"\n         {C.warn(f'Marcador #{idx}: {ex}')}")
                        try:
                            self._forzar_cerrar_modal()
                            self.driver.switch_to.default_content()
                            self._ir_nivel1_mapa()
                        except: pass

                print()  # salto de línea tras barra de progreso

            except TimeoutException:
                print(f"         {C.warn('Sin marcadores detectados.')}")
            except Exception as e:
                print(f"         {C.err(str(e))}")
            finally:
                self.driver.switch_to.default_content()

        return inventario

    # ── FASE 2: DESCARGA ──────────────────────────────────────────────────────

    def descargar_seleccion(self, seleccion: list, inventario: dict):
        total_deps = len(seleccion)

        for dep_i, (dep, tipo_filtro, nombre_filtro) in enumerate(seleccion, 1):
            dep_label = dep_display(dep)

            print()
            print(f"  {C.BG_CYAN}{C.BOLD}  {dep_i}/{total_deps}  {dep_label}  {C.RESET}")
            print(f"  {C.GRAY}{'─' * 64}{C.RESET}")

            try:
                self.driver.get(
                    f"https://www.senamhi.gob.pe/main.php?dp={dep}&p=estaciones")
                time.sleep(3)
                self._ir_nivel1_mapa()
            except Exception as e:
                print(f"  {C.err(f'Error cargando {dep_label}: {e}')}")
                continue

            MARCADOR = ".leaflet-marker-icon"
            try:
                self.wait.until(EC.presence_of_all_elements_located(
                    (By.CSS_SELECTOR, MARCADOR)))
                time.sleep(2)
                marcadores = self.driver.find_elements(By.CSS_SELECTOR, MARCADOR)
                total      = len(marcadores)
                print(f"  {C.ok(f'{total} estaciones en {dep_label}')}\n")

                for idx in range(total):
                    try:
                        marcadores = self.driver.find_elements(By.CSS_SELECTOR, MARCADOR)
                        if idx >= len(marcadores): break

                        self.driver.execute_script("arguments[0].click();", marcadores[idx])
                        time.sleep(3)

                        self._extraer_estacion(dep, dep_label, idx, total,
                                               tipo_filtro, nombre_filtro)

                    except Exception as ex:
                        print(f"  {C.warn(f'Marcador #{idx}: {ex}')}")
                        self._forzar_cerrar_modal()

            except TimeoutException:
                print(f"  {C.warn(f'Sin marcadores en {dep_label}.')}")
            except Exception as e:
                print(f"  {C.err(str(e))}")
            finally:
                self.driver.switch_to.default_content()

    def _extraer_estacion(self, dep_url, dep_label, idx, total,
                          tipo_filtro, nombre_filtro):
        try:
            popup = self.wait.until(EC.presence_of_element_located(
                (By.CSS_SELECTOR, ".leaflet-popup-content")))
            time.sleep(1)
            self.driver.switch_to.frame(popup.find_element(By.TAG_NAME, "iframe"))

            # ── Pestaña Tabla ──
            try:
                tab = self.wait.until(EC.presence_of_element_located((By.ID, "tabla-tab")))
                time.sleep(1)
                self.driver.execute_script("arguments[0].click();", tab)
            except TimeoutException:
                print(f"  {C.warn('Pestaña Tabla no encontrada.')}")
                return

            try:
                WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.ID, "CBOFiltro")))
                time.sleep(5)
            except TimeoutException:
                print(f"  {C.warn('Timeout esperando tabla.')}")
                return

            nombre, tipo_carpeta, dep_carpeta = self._leer_metadatos(dep_url)

            # ── Filtros de selección ──
            if nombre_filtro and nombre.upper() != nombre_filtro.upper():
                print(f"  {C.skip(nombre)}")
                return
            if tipo_filtro and tipo_carpeta != tipo_filtro:
                print(f"  {C.skip(nombre)}")
                return

            ico = icono_tipo(tipo_carpeta)
            bar = progreso_barra(idx + 1, total, 18)
            print(f"\n  {bar}")
            print(f"  {ico}  {C.BOLD}{C.WHITE}{nombre}{C.RESET}  "
                  f"{C.GRAY}·{C.RESET}  {C.DIM}{tipo_carpeta}{C.RESET}  "
                  f"{C.GRAY}·{C.RESET}  {C.CYAN}{dep_carpeta}{C.RESET}")

            ruta_final = os.path.join(self.base_dir, dep_carpeta, tipo_carpeta, nombre)
            os.makedirs(ruta_final, exist_ok=True)

            # ── Fechas disponibles ──
            try:
                fechas = [o.text.strip()
                          for o in Select(self.driver.find_element(
                              By.ID, "CBOFiltro")).options
                          if o.text.strip()]
                print(f"  {C.GRAY}    {len(fechas)} meses disponibles{C.RESET}")
            except:
                print(f"  {C.warn('Sin fechas disponibles.')}")
                return

            ok_count  = 0
            skip_count = 0

            for fecha in fechas:
                try:
                    sel_el  = WebDriverWait(self.driver, 10).until(
                        EC.presence_of_element_located((By.ID, "CBOFiltro")))
                    sel_obj = Select(sel_el)
                    if sel_obj.first_selected_option.text.strip() != fecha:
                        sel_obj.select_by_visible_text(fecha)
                        time.sleep(3)

                    self._reconectar_completo()
                    self.limpiar_temp()

                    try:
                        btn = WebDriverWait(self.driver, 15).until(
                            EC.presence_of_element_located((By.ID, "export2")))
                        self.driver.execute_script("arguments[0].click();", btn)

                        archivo = self.wait_for_download(timeout=10)
                        if archivo:
                            destino = os.path.join(ruta_final, f"{limpiar_nombre(fecha)}.csv")
                            if os.path.exists(destino): os.remove(destino)
                            shutil.move(archivo, destino)
                            ok_count += 1
                            print(f"  {C.dl(f'{fecha}.csv')}", end="  ")
                        else:
                            skip_count += 1
                            print(f"  {C.GRAY}· {fecha} (vacío){C.RESET}", end="  ")
                    except TimeoutException:
                        skip_count += 1
                        print(f"  {C.GRAY}· {fecha} (sin export){C.RESET}", end="  ")

                    self.driver.switch_to.default_content()
                    self._ir_nivel1_mapa()
                    self._ir_nivel2_modal()

                except Exception as ef:
                    print(f"\n  {C.warn(f'Error {fecha}: {ef}')}")
                    try:
                        self.driver.switch_to.default_content()
                        self._ir_nivel1_mapa()
                        self._ir_nivel2_modal()
                    except: pass

            print(f"\n  {C.ok(f'{ok_count} archivos descargados')}  "
                  f"{C.GRAY}{skip_count} vacíos{C.RESET}")

        except Exception as e:
            print(f"  {C.err(f'Error crítico: {e}')}")
        finally:
            try: self.driver.switch_to.parent_frame()
            except: pass
            self._forzar_cerrar_modal()

    def cerrar(self):
        print(f"\n  {C.info('Cerrando navegador...')}")
        try: self.driver.quit()
        except: pass
        shutil.rmtree(self.temp_dir, ignore_errors=True)


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    banner()

    # ── Ruta de destino ──────────────────────────────────────────────────────
    seccion("CONFIGURACIÓN", "⚙")
    ruta_default = os.path.join(os.path.expanduser("~"), "Desktop", "estaciones_senamhi")
    print(f"  Ruta de descarga {C.GRAY}(Enter para usar la predeterminada){C.RESET}:")
    print(f"  {C.DIM}{ruta_default}{C.RESET}")
    ruta_input = input(f"  {C.CYAN}›{C.RESET} ").strip()
    base_dir   = ruta_input if ruta_input else ruta_default
    print(f"  {C.ok(f'Destino: {base_dir}')}")

    print()
    print(f"  Versión de Chrome {C.GRAY}(Enter para usar 146){C.RESET}:")
    v_input    = input(f"  {C.CYAN}›{C.RESET} ").strip()
    version    = int(v_input) if v_input.isdigit() else 146
    print(f"  {C.ok(f'Chrome versión: {version}')}")

    scraper = SenamhiScraper.__new__(SenamhiScraper)
    scraper.base_dir = base_dir
    scraper.temp_dir = os.path.abspath(
        os.path.join(os.path.dirname(os.path.abspath(base_dir)), "temp_downloads"))
    os.makedirs(scraper.base_dir, exist_ok=True)
    os.makedirs(scraper.temp_dir, exist_ok=True)

    options = uc.ChromeOptions()
    options.add_experimental_option("prefs", {
        "download.default_directory":                         scraper.temp_dir,
        "download.prompt_for_download":                       False,
        "download.directory_upgrade":                         True,
        "safebrowsing.enabled":                               True,
        "profile.default_content_settings.popups":           0,
        "profile.default_content_setting_values.automatic_downloads": 1,
    })
    print(f"\n  {C.info('Iniciando Chrome...')}")
    scraper.driver = uc.Chrome(options=options, version_main=version)
    scraper.driver.execute_cdp_cmd("Browser.setDownloadBehavior", {
        "behavior": "allow", "downloadPath": scraper.temp_dir, "eventsEnabled": True
    })
    scraper.wait = WebDriverWait(scraper.driver, 45)
    print(f"  {C.ok('Navegador listo.')}")

    try:
        # ── Inventario ───────────────────────────────────────────────────────
        if os.path.exists(INVENTARIO_FILE):
            print()
            print(f"  {C.info(f'Inventario previo encontrado: {C.YELLOW}{INVENTARIO_FILE}{C.RESET}')}")
            resp = input(f"  {C.CYAN}›{C.RESET} ¿Usar inventario existente? {C.GRAY}[S/n]{C.RESET}: ").strip().lower()
            if resp in ("", "s", "si", "sí", "y", "yes"):
                with open(INVENTARIO_FILE, "r", encoding="utf-8") as f:
                    inventario = json.load(f)
                total_inv = sum(len(e) for d in inventario.values() for e in d.values())
                print(f"  {C.ok(f'Inventario cargado — {total_inv} estaciones.')}")
            else:
                inventario = scraper.sondear_inventario()
                with open(INVENTARIO_FILE, "w", encoding="utf-8") as f:
                    json.dump(inventario, f, ensure_ascii=False, indent=2)
                print(f"\n  {C.ok(f'Inventario guardado → {INVENTARIO_FILE}')}")
        else:
            print()
            print(f"  {C.info('No hay inventario previo. Iniciando sondeo...')}")
            print(f"  {C.GRAY}(Solo ocurre una vez, luego se reutiliza el archivo guardado.){C.RESET}")
            inventario = scraper.sondear_inventario()
            with open(INVENTARIO_FILE, "w", encoding="utf-8") as f:
                json.dump(inventario, f, ensure_ascii=False, indent=2)
            print(f"\n  {C.ok(f'Inventario guardado → {INVENTARIO_FILE}')}")

        # ── Mostrar inventario y seleccionar ─────────────────────────────────
        mostrar_inventario(inventario)
        seleccion = menu_seleccion(inventario)

        # ── Resumen de confirmación ──────────────────────────────────────────
        print()
        seccion("CONFIRMACIÓN DE DESCARGA", "📥")
        for (dep, tipo, est) in seleccion:
            if est:
                print(f"  {C.CYAN}·{C.RESET} {dep_display(dep)}  →  {tipo}  →  {C.BOLD}{est}{C.RESET}")
            elif tipo:
                print(f"  {C.CYAN}·{C.RESET} {dep_display(dep)}  →  {tipo}  →  {C.GRAY}(todas){C.RESET}")
            else:
                print(f"  {C.CYAN}·{C.RESET} {dep_display(dep)}  →  {C.GRAY}(departamento completo){C.RESET}")
        print()
        print(f"  {C.GRAY}Destino: {base_dir}{C.RESET}")
        print()
        conf = input(f"  {C.CYAN}›{C.RESET} ¿Confirmar descarga? {C.GRAY}[S/n]{C.RESET}: ").strip().lower()
        if conf not in ("", "s", "si", "sí", "y", "yes"):
            print(f"\n  {C.warn('Descarga cancelada.')}")
            return

        # ── Descarga ─────────────────────────────────────────────────────────
        seccion("FASE 2 — DESCARGA DE DATOS", "⬇")
        scraper.descargar_seleccion(seleccion, inventario)

        print()
        print(f"  {C.GREEN}{'━' * 64}{C.RESET}")
        print(f"  {C.BOLD}{C.GREEN}✓  Descarga completada.{C.RESET}")
        print(f"  {C.GRAY}Archivos en: {base_dir}{C.RESET}")
        print(f"  {C.GREEN}{'━' * 64}{C.RESET}")

    except KeyboardInterrupt:
        print(f"\n\n  {C.warn('Proceso detenido por el usuario.')}")
    except Exception as e:
        print(f"\n  {C.err(f'Error fatal: {e}')}")
    finally:
        scraper.cerrar()
        print(f"\n  {C.GRAY}Script finalizado.{C.RESET}\n")


if __name__ == "__main__":
    main()
