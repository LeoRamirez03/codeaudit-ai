# Caso ficticio con defectos intencionales; NO utilizar en producción.
def buscar_cliente(conn, cliente_id):
    try:
        query = f"SELECT * FROM clientes WHERE id = {cliente_id}"
        return conn.execute(query).fetchall()
    except:
        pass
