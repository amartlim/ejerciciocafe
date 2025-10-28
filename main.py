from smartcoffee import Cliente, Empleado, Producto, Pedido, SmartCoffeeDB

# Inicializar base de datos
db = SmartCoffeeDB()

# Crear objetos (modelo UML)
cliente1 = Cliente("Laura Gómez", "laura@correo.com")
empleado1 = Empleado("Carlos Ruiz", "Barista", "Mañana")
prod1 = Producto("Capuchino", "Bebida", 2.50)
prod2 = Producto("Croissant", "Comida", 1.80)

# Crear pedido
pedido1 = Pedido(cliente1, empleado1, [prod1, prod2])
print(pedido1)

# Guardar cliente en la BD
db.insertar_cliente(cliente1)

# Consultar clientes
print("\nClientes en la base de datos:")
for c in db.listar_clientes():
    print(c)

db.cerrar()
