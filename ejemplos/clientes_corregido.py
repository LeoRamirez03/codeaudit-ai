# Ejemplo para sqlite3 de Python; otros motores usan sus propios placeholders.
def buscar_cliente(conn, cliente_id: int):
    consulta = "SELECT id, nombre FROM clientes WHERE id = ?"
    return conn.execute(consulta, (cliente_id,)).fetchall()
