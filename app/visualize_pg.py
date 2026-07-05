import psycopg
import networkx as nx
from pyvis.network import Network

PG_CONN_STRING = "dbname=mydb user=admin password=rana1234 host=127.0.0.1 port=5432"

def generate_postgres_graph():
    # 1. Initialize empty NetworkX Graph graph object structure
    G = nx.DiGraph()
    
    # 2. Extract active rows using native SQL/PGQ graph schema bindings
    with psycopg.connect(PG_CONN_STRING) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT * FROM GRAPH_TABLE (ecommerce_graph
                    MATCH (c IS customer) -[o IS BOUGHT]-> (p IS product)
                    COLUMNS (c.name AS customer, p.title AS product, o.order_id AS order_id)
                );
            """)
            rows = cur.fetchall()
            
    # 3. Build Node network vertices mapping categories dynamically
    for customer_name, product_title, order_id in rows:
        G.add_node(customer_name, label=customer_name, color="#3498db", size=25, title="Customer")
        G.add_node(product_title, label=product_title, color="#2ecc71", size=20, title="Product")
        G.add_edge(customer_name, product_title, label=f"BOUGHT (ID: {order_id})", color="#95a5a6")

    # 4. Export compiled data topology map straight to an interactive HTML frame UI
    net = Network(height="750px", width="100%", bgcolor="#222222", font_color="white", directed=True)
    net.from_nx(G)
    net.toggle_physics(True)
    
    output_file = "postgres_graph.html"
    net.write_html(output_file)
    print(f"[Success]: Interactive graph generated! Open '{output_file}' in your browser.")

if __name__ == "__main__":
    generate_postgres_graph()