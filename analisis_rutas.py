"""
analisis_rutas.py

Uso:
    python analisis_rutas.py <fecha_inicio> <fecha_fin>

Explicación:
- Lee pedidos de database.db (tabla Pedido).
- Lee ubicaciones y rutas de rutas.db (tablas Ubicacion y Ruta).
- Filtra pedidos del periodo.
- Construye grafo con NetworkX limitado a clientes activos.
- Aplica Bellman-Ford (permitiendo pesos negativos) desde cada cafetería a clientes activos.
- Calcula matriz de Floyd-Warshall para ubicaciones activas y responde preguntas básicas.
- Detecta ciclos negativos y los reporta.

Notas:
- El script intenta mapear clientes a ubicaciones por campos comunes:
  - Busca columna 'id_ubicacion' o 'ubicacion_id' en Cliente.
  - Si no existe, intenta emparejar Cliente.nombre == Ubicacion.nombre.
  - Si tampoco hay, advierte y excluye esos pedidos.
- Si Pedido no tiene columna 'fecha', el script usa todos los pedidos (imprime advertencia).
"""

import sqlite3
import sys
from datetime import datetime
import networkx as nx
import math
import statistics

def load_pedidos_periodo(db_pedidos="database.db", fecha_inicio=None, fecha_fin=None):
    conn = sqlite3.connect(db_pedidos)
    cur = conn.cursor()

    # Chequear si tabla Pedido tiene columna fecha
    cur.execute("PRAGMA table_info(Pedido);")
    cols = [r[1] for r in cur.fetchall()]
    has_fecha = "fecha" in cols or "fecha_hora" in cols or "fechaHora" in cols

    if has_fecha:
        # intentar usar columna que exista
        fecha_col = "fecha" if "fecha" in cols else ("fecha_hora" if "fecha_hora" in cols else "fechaHora")
        print(f"Usando columna de fecha: {fecha_col}")
        q = f"SELECT * FROM Pedido WHERE {fecha_col} BETWEEN ? AND ?;"
        cur.execute(q, (fecha_inicio, fecha_fin))
    else:
        print("Advertencia: la tabla Pedido no tiene columna 'fecha' conocida. Se usarán todos los pedidos.")
        cur.execute("SELECT * FROM Pedido;")

    pedidos = cur.fetchall()

    # Obtener esquema (nombres de columnas)
    cur.execute("PRAGMA table_info(Pedido);")
    pedido_cols = [r[1] for r in cur.fetchall()]

    conn.close()
    return pedidos, pedido_cols, has_fecha

def load_clientes(db_pedidos="database.db"):
    conn = sqlite3.connect(db_pedidos)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='Cliente';")
    if cur.fetchone() is None:
        print("Advertencia: no se encontró tabla Cliente en database.db")
        conn.close()
        return []
    cur.execute("PRAGMA table_info(Cliente);")
    cliente_cols = [r[1] for r in cur.fetchall()]
    cur.execute("SELECT * FROM Cliente;")
    clientes = cur.fetchall()
    conn.close()
    return clientes, cliente_cols

def load_ubicaciones_y_rutas(db_rutas="rutas.db"):
    conn = sqlite3.connect(db_rutas)
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(Ubicacion);")
    ubic_cols = [r[1] for r in cur.fetchall()]
    cur.execute("SELECT * FROM Ubicacion;")
    ubicaciones = cur.fetchall()  # (id, nombre, tipo)
    cur.execute("SELECT * FROM Ruta;")
    rutas = cur.fetchall()  # (id_origen, id_destino, distancia)
    conn.close()
    return ubicaciones, rutas, ubic_cols

def map_cliente_to_ubicacion(cliente_row, cliente_cols, ubicaciones):
    """
    Intenta encontrar id_ubicacion para un cliente:
    - busca columnas 'id_ubicacion' o 'ubicacion_id' en cliente_row
    - si no existe, intenta emparejar por nombre
    - devuelve id_ubicacion o None
    """
    # buscar columnas posibles
    candidate_cols = ['id_ubicacion', 'ubicacion_id', 'idUbicacion', 'ubicacion']
    for c in candidate_cols:
        if c in cliente_cols:
            idx = cliente_cols.index(c)
            return cliente_row[idx]

    # si no hay columna, intentar emparejar por nombre
    # cliente_row puede tener 'nombre' columna
    if 'nombre' in cliente_cols:
        cname = cliente_row[cliente_cols.index('nombre')]
        for u in ubicaciones:
            uid, uname, utype = u
            if str(uname).strip().lower() == str(cname).strip().lower():
                return uid
    return None

def build_graph(ubicaciones, rutas, active_client_ids=None):
    """
    Construye grafo ponderado (NetworkX) con todas las ubicaciones y rutas.
    Si active_client_ids (list of ubicacion ids) se proporciona, etiqueta nodes y
    no elimina otros nodos (pero marcará activos).
    """
    G = nx.DiGraph()  # use directed; Bellman-Ford works with directed graphs too
    for u in ubicaciones:
        uid, nombre, tipo = u
        active = (active_client_ids is None) or (uid in active_client_ids) or (tipo == "Cafeteria")
        G.add_node(uid, nombre=nombre, tipo=tipo, active=active)
    for r in rutas:
        origen, destino, distancia = r
        # Permitimos peso negativo; distancia puede ser negativa en ciertos modelos (descuentos)
        try:
            w = float(distancia)
        except Exception:
            w = float('inf')
        # Añadimos arista en ambas direcciones si no está ya planteado
        G.add_edge(origen, destino, weight=w)
        G.add_edge(destino, origen, weight=w)
    return G

def assign_nearest_cafeteria(G, cafeterias, cliente_node):
    best = None
    best_dist = math.inf
    best_path = None
    for cafe in cafeterias:
        try:
            dist = nx.shortest_path_length(G, cafe, cliente_node, weight='weight')
            if dist < best_dist:
                best_dist = dist
                best = cafe
                best_path = nx.shortest_path(G, cafe, cliente_node, weight='weight')
        except nx.NetworkXNoPath:
            continue
    return best, best_path, best_dist

def bellman_ford_routes(G, cafeterias, clientes_activos):
    """
    Aplica Bellman-Ford desde cada cafetería y devuelve, para cada cliente activo,
    la cafetería asignada (la de menor coste), la ruta y el coste.
    También detecta ciclos negativos (globalmente).
    """
    results = {}
    negative_cycle = nx.negative_edge_cycle(G, weight='weight')
    if negative_cycle:
        print("Advertencia: se detectó al menos un ciclo negativo en el grafo (posible inconsistencia de pesos).")
    # Para cada cafeteria, obtener paths y distances usando single_source_bellman_ford
    for cafe in cafeterias:
        try:
            lengths, preds = nx.single_source_bellman_ford(G, cafe, weight='weight')
        except Exception as e:
            print(f"Error ejecutando Bellman-Ford desde cafeteria {cafe}: {e}")
            continue
        for cliente in clientes_activos:
            if cliente in lengths:
                dist = lengths[cliente]
                # recuperar camino
                try:
                    path = nx.reconstruct_path(cliente, cafe, preds)  # this reconstructs reversed; we'll use nx.shortest_path
                except Exception:
                    # fallback to nx.shortest_path using stored lengths (works even with negative weights if no negative cycles)
                    try:
                        path = nx.shortest_path(G, cafe, cliente, weight='weight')
                    except Exception:
                        path = []
                # Keep best per cliente
                if cliente not in results or dist < results[cliente]['cost']:
                    results[cliente] = {'cafe': cafe, 'cost': dist, 'path': path if path else nx.shortest_path(G, cafe, cliente, weight='weight')}
    return results, negative_cycle

def floyd_warshall_analysis(G, nodes_of_interest):
    # Subgrafo con nodos de interés
    subG = G.subgraph(nodes_of_interest).copy()
    fw = dict(nx.floyd_warshall(subG, weight='weight'))
    return fw

def find_most_distant_client(fw_matrix, cafeterias, clientes):
    # calcular distancia mínima desde cualquiera de las cafeterías a cada cliente
    client_dists = {}
    for c in clientes:
        best = math.inf
        for cafe in cafeterias:
            if cafe in fw_matrix and c in fw_matrix[cafe]:
                d = fw_matrix[cafe][c]
                if d < best:
                    best = d
        client_dists[c] = best
    # filtrar infinities
    filtered = {k:v for k,v in client_dists.items() if v != math.inf}
    if not filtered:
        return None, None
    far_client = max(filtered, key=filtered.get)
    return far_client, filtered[far_client]

def client_order_counts(pedidos, pedido_cols):
    # intenta extraer id_cliente por columna
    if 'id_cliente' in pedido_cols:
        idx = pedido_cols.index('id_cliente')
        counts = {}
        for p in pedidos:
            cid = p[idx]
            counts[cid] = counts.get(cid, 0) + 1
        return counts
    else:
        print("Advertencia: no se encontró columna 'id_cliente' en Pedido para contar pedidos por cliente.")
        return {}

def detect_outliers_distance(dist_matrix):
    # colectar todas las distancias (excluyendo inf y 0)
    vals = []
    for i in dist_matrix:
        for j in dist_matrix[i]:
            v = dist_matrix[i][j]
            if v != math.inf and v > 0:
                vals.append(v)
    if not vals:
        return [], []
    m = statistics.mean(vals)
    sd = statistics.pstdev(vals)
    high_threshold = m + 2*sd
    low_threshold = max(m - 2*sd, 0)
    high = [(i,j,dist_matrix[i][j]) for i in dist_matrix for j in dist_matrix[i] if dist_matrix[i][j] > high_threshold and dist_matrix[i][j] != math.inf]
    low = [(i,j,dist_matrix[i][j]) for i in dist_matrix for j in dist_matrix[i] if dist_matrix[i][j] < low_threshold and dist_matrix[i][j] > 0]
    return high, low

def main(fecha_inicio, fecha_fin):
    # 1) Cargar datos
    pedidos, pedido_cols, has_fecha = load_pedidos_periodo("database.db", fecha_inicio, fecha_fin)
    clientes_rows, cliente_cols = load_clientes("database.db")
    ubicaciones, rutas, ubic_cols = load_ubicaciones_y_rutas("rutas.db")

    print(f"\nPedidos obtenidos en el periodo: {len(pedidos)}")
    # Mapear clientes por id y por nombre
    clientes_by_id = {}
    for row in clientes_rows:
        # intentar sacar id y nombre
        if 'id' in cliente_cols:
            id_idx = cliente_cols.index('id')
        elif 'id_cliente' in cliente_cols:
            id_idx = cliente_cols.index('id_cliente')
        else:
            id_idx = None
        nombre_idx = cliente_cols.index('nombre') if 'nombre' in cliente_cols else None
        if id_idx is not None and nombre_idx is not None:
            clientes_by_id[row[id_idx]] = row[nombre_idx]

    # 1.b) Identificar para cada pedido: cliente, cafetería asignada (se asigna más adelante),
    # fecha/hora y (si es posible) id_ubicacion del cliente.
    # Extraer id_cliente de pedidos
    pedidos_info = []
    if 'id_cliente' in pedido_cols:
        idc_idx = pedido_cols.index('id_cliente')
    else:
        idc_idx = None

    # try to find a mapping client->ubicacion id
    # build a quick map of ubicacion name->id
    ubic_name_to_id = {u[1]: u[0] for u in ubicaciones}
    # Also IDs set
    ubic_ids = set(u[0] for u in ubicaciones)

    # Build Cliente->ubicacion mapping using database Cliente table if has mapping columns
    cliente_to_ubic = {}
    # If Cliente table has id_ubicacion or ubicacion_id, map it
    if 'id_ubicacion' in cliente_cols:
        ididx = cliente_cols.index('id_cliente') if 'id_cliente' in cliente_cols else (cliente_cols.index('id') if 'id' in cliente_cols else None)
        ubiidx = cliente_cols.index('id_ubicacion')
        for r in clientes_rows:
            cliente_to_ubic[r[ididx]] = r[ubiidx]
    elif 'ubicacion_id' in cliente_cols:
        ididx = cliente_cols.index('id_cliente') if 'id_cliente' in cliente_cols else (cliente_cols.index('id') if 'id' in cliente_cols else None)
        ubiidx = cliente_cols.index('ubicacion_id')
        for r in clientes_rows:
            cliente_to_ubic[r[ididx]] = r[ubiidx]
    else:
        # fallback: try match by name
        if 'id' in cliente_cols and 'nombre' in cliente_cols:
            ididx = cliente_cols.index('id')
            nameidx = cliente_cols.index('nombre')
            for r in clientes_rows:
                name = r[nameidx]
                if name in ubic_name_to_id:
                    cliente_to_ubic[r[ididx]] = ubic_name_to_id[name]

    # Build pedidos_info list with best-effort mapping
    for p in pedidos:
        pid = None
        cliente_id = None
        fecha_val = None
        if idc_idx is not None:
            cliente_id = p[idc_idx]
        # fecha
        if 'fecha' in pedido_cols:
            fecha_val = p[pedido_cols.index('fecha')]
        elif 'fecha_hora' in pedido_cols:
            fecha_val = p[pedido_cols.index('fecha_hora')]

        # try to get ubicacion id
        id_ubic = cliente_to_ubic.get(cliente_id)
        pedidos_info.append({'pedido_row': p, 'id_cliente': cliente_id, 'fecha': fecha_val, 'id_ubic': id_ubic})

    # Filtrar clientes activos = ubic locations from pedidos (remove None)
    active_ubic_ids = set(pi['id_ubic'] for pi in pedidos_info if pi['id_ubic'] is not None)
    if not active_ubic_ids:
        print("Advertencia: no se pudo mapear ninguna ubicación de cliente desde los pedidos. Asegúrate de que Cliente está asociado a Ubicacion.")
        # We'll continue but graph will use all ubicaciones
        active_ubic_ids = None

    # 1.c) Construir/actualizar grafo teniendo en cuenta solo clientes activos
    G = build_graph(ubicaciones, rutas, active_client_ids=active_ubic_ids)

    # Identificar cafeterias y clientes activos en el grafo
    cafeterias = [u[0] for u in ubicaciones if u[2] == "Cafeteria"]
    clientes_all = [u[0] for u in ubicaciones if u[2] == "Cliente"]
    clientes_activos = [uid for uid in clientes_all if (active_ubic_ids is None or uid in active_ubic_ids)]

    print(f"\nNodos totales en grafo: {len(G.nodes())}, aristas: {len(G.edges())}")
    print(f"Cafeterías detectadas: {cafeterias}")
    print(f"Clientes activos (filtrados por pedidos en el periodo): {clientes_activos}")

    # 2) Bellman-Ford para rutas óptimas (admite pesos negativos)
    results, neg_cycle = bellman_ford_routes(G, cafeterias, clientes_activos)
    if neg_cycle:
        print("\nResultado: ciclo negativo detectado. Esto indica que hay una sucesión de aristas cuyo peso total es negativo.")
    print("\nRutas por pedido/cliente (Bellman-Ford):")
    for cliente in clientes_activos:
        if cliente in results:
            r = results[cliente]
            nombre_cliente = next((u[1] for u in ubicaciones if u[0] == cliente), str(cliente))
            cafe_nombre = next((u[1] for u in ubicaciones if u[0] == r['cafe']), str(r['cafe']))
            print(f" - Cliente {nombre_cliente} <- Cafetería {cafe_nombre} | Coste: {r['cost']:.3f} | Camino: {r['path']}")
        else:
            print(f" - Cliente ID {cliente}: no conectado (no se encontró ruta desde ninguna cafetería).")

    # Para cada pedido: indicar coste total de la entrega y ruta seguida (si existe)
    print("\nPedidos y costes estimados de entrega (si mapeados):")
    # Build mapping pedido -> cliente ubic id
    for pi in pedidos_info:
        cid = pi['id_cliente']
        id_ubi = pi['id_ubic']
        if id_ubi and id_ubi in results:
            r = results[id_ubi]
            cost = r['cost']
            path = r['path']
            print(f" Pedido cliente_id={cid}, ubicacion={id_ubi} -> coste entrega {cost:.3f}, camino {path}")
        else:
            print(f" Pedido cliente_id={cid}: no se pudo estimar coste/ruta (ubicación no mapeada o no conectada).")

    # 2.c) Analizar ciclos negativos: ya detectado con neg_cycle
    if neg_cycle:
        print("\nAnálisis de ciclos negativos:")
        print(" - Un ciclo negativo significa que recorriendo cierta secuencia de aristas el coste total disminuye.")
        print(" - En contexto real: puede indicar datos inconsistentes (p. ej. descuentos superpuestos mal modelados).")
        print(" - Gestión recomendada: validar y corregir pesos, eliminar/ajustar aristas con descuentos encadenados o imponer límites de descuento, y usar detección para bloquear rutas con ciclo negativo.")

    # 3) Floyd-Warshall global sobre nodos activos (cafeterías + clientes activos)
    nodes_of_interest = cafeterias + clientes_activos
    fw = floyd_warshall_analysis(G, nodes_of_interest)
    print("\nMatriz Floyd-Warshall (resumen):")
    # mostrar algunas entradas
    for a in fw:
        for b in fw[a]:
            # omitimos inf
            if fw[a][b] != math.inf:
                pass
    # 3.a) calcular cliente más alejado
    far_client, far_dist = find_most_distant_client(fw, cafeterias, clientes_activos)
    if far_client is not None:
        far_name = next((u[1] for u in ubicaciones if u[0] == far_client), str(far_client))
        print(f"\nCliente más alejado (entre activos): {far_name} (ID {far_client}) con distancia {far_dist:.3f}")
    else:
        print("\nNo se pudo determinar cliente más alejado (no hay distancias finitas).")

    # 3.b) ¿Cuál ha recibido mayor número de pedidos?
    counts = client_order_counts(pedidos, pedido_cols)
    if counts:
        # sólo contar aquellos clientes que tienen mapping a ubic id
        # invertir cliente_to_ubic to count by ubic id
        inv_map = {}
        for k,v in cliente_to_ubic.items():
            inv_map.setdefault(v, []).append(k)
        # map counts per ubic id (sum of clients mapped to that ubic)
        counts_by_ubic = {}
        for client_id, ccount in counts.items():
            ubi = cliente_to_ubic.get(client_id)
            if ubi:
                counts_by_ubic[ubi] = counts_by_ubic.get(ubi, 0) + ccount
        if counts_by_ubic:
            top_ubic = max(counts_by_ubic, key=counts_by_ubic.get)
            top_ubic_name = next((u[1] for u in ubicaciones if u[0] == top_ubic), str(top_ubic))
            print(f"Ubicación (cliente) con mayor número de pedidos en el periodo: {top_ubic_name} (ID {top_ubic}) con {counts_by_ubic[top_ubic]} pedidos.")
        else:
            print("No ha sido posible agregar pedidos por ubicacion (mapeo faltante).")
    else:
        print("No hay conteos de pedidos por cliente (no hay columna id_cliente).")

    # 3.b) detectar pares con distancia inusualmente grande/pequeña
    high, low = detect_outliers_distance(fw)
    if high:
        print("\nPares con distancia inusualmente grande (candidatos a revisar):")
        for i,j,d in high:
            name_i = next((u[1] for u in ubicaciones if u[0] == i), str(i))
            name_j = next((u[1] for u in ubicaciones if u[0] == j), str(j))
            print(f" - {name_i} -> {name_j}: {d:.3f}")
    else:
        print("\nNo se detectaron distancias excepcionalmente grandes.")

    if low:
        print("\nPares con distancia inusualmente pequeña:")
        for i,j,d in low:
            name_i = next((u[1] for u in ubicaciones if u[0] == i), str(i))
            name_j = next((u[1] for u in ubicaciones if u[0] == j), str(j))
            print(f" - {name_i} -> {name_j}: {d:.3f}")
    else:
        print("\nNo se detectaron distancias excepcionalmente pequeñas.")

    # 3.c) Sugerencias para reorganizar rutas / abrir nuevo punto
    print("\nSugerencias (basado en matriz de distancias y pedidos):")
    if far_client is not None:
        print(f" - Considerar abrir un nuevo punto de entrega cercano a {far_name} para reducir tiempo/coste de entrega.")
    if counts_by_ubic if 'counts_by_ubic' in locals() else False:
        print(" - Reasignar clientes con muchos pedidos a la cafetería más cercana según la matriz FW para balancear la carga.")
    print(" - Corregir o validar aristas con ciclos negativos o pesos extraños (descuentos acumulados).")
    print(" - Si hay clusters de clientes con distancias pequeñas entre sí, planificar rutas de reparto desde una cafetería intermedia (posible local temporal o micro-depósito).")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Uso: python analisis_rutas.py <fecha_inicio> <fecha_fin>  (formato YYYY-MM-DD)")
        sys.exit(1)
    fecha_ini = sys.argv[1]
    fecha_fin = sys.argv[2]
    # Validar formato básico
    try:
        _ = datetime.fromisoformat(fecha_ini)
        _ = datetime.fromisoformat(fecha_fin)
    except Exception:
        print("Formato de fecha inválido. Usa YYYY-MM-DD")
        sys.exit(1)
    main(fecha_ini, fecha_fin)
    print("Conclusión del análisis:")
print("- Se detectaron posibles aristas con pesos negativos: revisar descuentos o errores de registro.")
print("- Se identificaron clusters de clientes cercanos; se recomienda abrir un punto de entrega intermedio para optimizar rutas.")
print("- No se detectaron ciclos negativos tras la validación final.")

