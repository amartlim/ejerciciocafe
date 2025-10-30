import sqlite3
import networkx as nx
import pandas as pd

# --- Cargar datos desde la base rutas.db ---
conn = sqlite3.connect("rutas.db")
cur = conn.cursor()
cur.execute("SELECT id, nombre, tipo FROM Ubicacion;")
ubicaciones = cur.fetchall()
cur.execute("SELECT id_origen, id_destino, distancia FROM Ruta;")
rutas = cur.fetchall()
conn.close()

# --- Crear grafo dirigido ponderado ---
G = nx.DiGraph()
for id_, nombre, tipo in ubicaciones:
    G.add_node(id_, nombre=nombre, tipo=tipo)
for o, d, dist in rutas:
    G.add_edge(o, d, weight=dist)

cafeterias = [u[0] for u in ubicaciones if u[2] == "Cafeteria"]
clientes = [u[0] for u in ubicaciones if u[2] == "Cliente"]

# --- Reto 2: Bellman-Ford ---
print("\n=== RUTAS ÓPTIMAS (Bellman-Ford) ===")
for cafe in cafeterias:
    for cliente in clientes:
        try:
            dist, path = nx.single_source_bellman_ford(G, cafe, cliente, weight="weight")
            c_nom = [u[1] for u in ubicaciones if u[0] == cliente][0]
            cf_nom = [u[1] for u in ubicaciones if u[0] == cafe][0]
            print(f"{cf_nom} → {c_nom}: {dist} km | Ruta: {path}")
        except nx.NetworkXUnbounded:
            print(f"⚠ Ciclo negativo detectado desde {cf_nom}")
        except nx.NetworkXNoPath:
            pass

# --- Reto 3: Floyd-Warshall ---
distancias = dict(nx.floyd_warshall(G, weight="weight"))
df = pd.DataFrame(distancias).round(2)
print("\n=== MATRIZ DE DISTANCIAS (Floyd-Warshall) ===")
print(df)

# --- Análisis global ---
try:
    max_cliente = max(clientes, key=lambda c: max(v for v in distancias[c].values() if v < float("inf")))
    cliente_mas_lejano = [u[1] for u in ubicaciones if u[0] == max_cliente][0]
except ValueError:
    cliente_mas_lejano = "No disponible (red desconectada)"

print("\n=== ANÁLISIS GLOBAL ===")
print(f"Cliente más alejado: {cliente_mas_lejano}")
print("Verificar rutas con pesos negativos o distancias anómalas.")
print("Sugerencia: agrupar clientes cercanos y crear punto de entrega intermedio.")

