import sqlite3
import networkx as nx
import matplotlib.pyplot as plt

# 1. Cargar datos desde SQLite
conn = sqlite3.connect("rutas.db")
cur = conn.cursor()

cur.execute("SELECT * FROM Ubicacion;")
ubicaciones = cur.fetchall()  # (id, nombre, tipo)

cur.execute("SELECT * FROM Ruta;")
rutas = cur.fetchall()  # (id_origen, id_destino, distancia)
conn.close()

# 2. Crear grafo ponderado
G = nx.Graph()
for u in ubicaciones:
    id_, nombre, tipo = u
    G.add_node(id_, nombre=nombre, tipo=tipo)

for r in rutas:
    origen, destino, distancia = r
    G.add_edge(origen, destino, weight=distancia)

# 3. Identificar cafeterías y clientes
cafeterias = [u[0] for u in ubicaciones if u[2] == "Cafeteria"]
clientes = [u[0] for u in ubicaciones if u[2] == "Cliente"]

# 4. Calcular la ruta más corta de cada cafetería a cada cliente
rutas_optimas = {}
for cliente in clientes:
    dist_min = float("inf")
    ruta_min = None
    cafeteria_min = None
    for cafe in cafeterias:
        try:
            dist = nx.shortest_path_length(G, cafe, cliente, weight="weight")
            if dist < dist_min:
                dist_min = dist
                ruta_min = nx.shortest_path(G, cafe, cliente, weight="weight")
                cafeteria_min = cafe
        except nx.NetworkXNoPath:
            continue
    if ruta_min:
        rutas_optimas[cliente] = (cafeteria_min, ruta_min, dist_min)

# 5. Mostrar rutas
for cliente_id, (cafe_id, camino, distancia) in rutas_optimas.items():
    cliente_nombre = [u[1] for u in ubicaciones if u[0] == cliente_id][0]
    cafe_nombre = [u[1] for u in ubicaciones if u[0] == cafe_id][0]
    print(f"Cliente: {cliente_nombre}, Cafetería: {cafe_nombre}, Distancia: {distancia}, Camino: {camino}")

# 6. Dibujar grafo
pos = nx.spring_layout(G, seed=42)
etiquetas = {u[0]: u[1] for u in ubicaciones}
nx.draw(G, pos, with_labels=True, labels=etiquetas, node_color="lightblue", node_size=1200)
nx.draw_networkx_edge_labels(G, pos, edge_labels=nx.get_edge_attributes(G, "weight"))

# Colorear rutas optimizadas
for _, (_, camino, _) in rutas_optimas.items():
    ruta_edges = list(zip(camino, camino[1:]))
    nx.draw_networkx_edges(G, pos, edgelist=ruta_edges, edge_color="red", width=3)

plt.title("Rutas óptimas desde cafeterías a clientes")
plt.show()
