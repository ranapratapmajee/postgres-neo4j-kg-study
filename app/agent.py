import os
import psycopg
from neo4j import GraphDatabase
from google import genai
from google.adk import Agent
from google.adk.models.lite_llm import LiteLlm

CLOUD_LLM = "gemini-2.5-flash"
LOCAL_LLM = LiteLlm(model="ollama_chat/qwen2.5:7b", base_url="http://localhost:11434")

LLM = LOCAL_LLM  

# DB Connection
PG_CONN_STRING = "dbname=mydb user=admin password=rana1234 host=127.0.0.1 port=5432"
NEO4J_URI = "bolt://localhost:7687"
NEO4J_AUTH = ("neo4j", "rana1234")

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY", "LOCAL_OLLAMA_BYPASS"))

# 1. POSTGRES GRAPH OPERATIONS

def initialize_postgres_schema():
    """Drops old assets, creates baseline SQL tables, and defines the SQL/PGQ metadata layer."""
    with psycopg.connect(PG_CONN_STRING, autocommit=True) as conn:
        with conn.cursor() as cur:
            # 1. Standard SQL: Cleanup
            cur.execute("""
                DROP PROPERTY GRAPH IF EXISTS ecommerce_graph; 
                DROP TABLE IF EXISTS orders; 
                DROP TABLE IF EXISTS products; 
                DROP TABLE IF EXISTS customers;
            """)
            
            # 2. Standard SQL: Physical Relational Schema
            cur.execute("CREATE TABLE customers (customer_id INT PRIMARY KEY, name TEXT NOT NULL);")
            cur.execute("CREATE TABLE products (product_id INT PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL);")
            cur.execute("CREATE TABLE orders (order_id INT PRIMARY KEY, customer_id INT REFERENCES customers, product_id INT REFERENCES products, order_date DATE DEFAULT CURRENT_DATE);")
            
            # 3. SQL/PGQ Extension: Logical Graph Projection Overlay
            cur.execute("""
                CREATE PROPERTY GRAPH ecommerce_graph
                VERTEX TABLES (
                    customers KEY (customer_id) LABEL customer,
                    products KEY (product_id) LABEL product
                )
                EDGE TABLES (
                    orders 
                    KEY (order_id)
                    SOURCE KEY (customer_id) REFERENCES customers (customer_id) 
                    DESTINATION KEY (product_id) REFERENCES products (product_id)
                    LABEL BOUGHT
                );
            """)

def add_postgres_purchase(order_id: int, customer_id: int, customer_name: str, product_id: int, product_title: str, product_category: str) -> str:
    """Standard SQL: Traditional Row Ingestion Layer."""
    with psycopg.connect(PG_CONN_STRING) as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO customers VALUES (%s, %s) ON CONFLICT DO NOTHING;", (customer_id, customer_name))
            cur.execute("INSERT INTO products VALUES (%s, %s, %s) ON CONFLICT DO NOTHING;", (product_id, product_title, product_category))
            cur.execute("INSERT INTO orders (order_id, customer_id, product_id) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING;", (order_id, customer_id, product_id))
    return "Logged to Postgres"

def get_postgres_recommendations(customer_name: str) -> str:
    """SQL/PGQ Extension: Evaluates collaborative filtering patterns via GRAPH_TABLE."""
    
    query = """
    SELECT DISTINCT peer_product 
    FROM GRAPH_TABLE (ecommerce_graph
        MATCH (c1 IS customer WHERE c1.name = %s) -[IS BOUGHT]-> (p1 IS product) <-[IS BOUGHT]- (c2 IS customer) -[IS BOUGHT]-> (p2 IS product)
        COLUMNS (p2.title AS peer_product)
    ) 
    EXCEPT
    SELECT DISTINCT owned_product 
    FROM GRAPH_TABLE (ecommerce_graph
        MATCH (c IS customer WHERE c.name = %s) -[IS BOUGHT]-> (p IS product)
        COLUMNS (p.title AS owned_product)
    );
    """
    
    with psycopg.connect(PG_CONN_STRING) as conn:
        with conn.cursor() as cur:
            cur.execute(query, (customer_name, customer_name))
            recommendations = [row[0] for row in cur.fetchall()]
            
            if recommendations:
                return f"Postgres SQL/PGQ Matches: {', '.join(recommendations)}"
            return "Postgres SQL/PGQ Matches: No hits."

# 2. NEO4J GRAPH OPERATIONS

def initialize_neo4j_schema():
    with GraphDatabase.driver(NEO4J_URI, auth=NEO4J_AUTH) as driver:
        with driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n;")

def add_neo4j_purchase(
    order_id: int, 
    customer_id: int, 
    customer_name: str, 
    product_id: int, 
    product_title: str, 
    product_category: str
) -> str:
    """Inserts or updates graph nodes and connects them with a BOUGHT edge."""
    
    query = """
    MERGE (c:Customer {customer_id: $c_id}) 
    SET c.name = $c_name 
    
    MERGE (p:Product {product_id: $p_id}) 
    SET p.title = $p_title, 
        p.category = $p_cat 
        
    MERGE (c)-[r:BOUGHT {order_id: $o_id}]->(p)
    """
    
    with GraphDatabase.driver(NEO4J_URI, auth=NEO4J_AUTH) as driver:
        with driver.session() as session:
            session.run(
                query, 
                c_id=customer_id, 
                c_name=customer_name, 
                p_id=product_id, 
                p_title=product_title, 
                p_cat=product_category, 
                o_id=order_id
            )
    return "Logged to Neo4j"

def get_neo4j_recommendations(customer_name: str) -> str:
    """Traverses the graph to find items purchased by peer shoppers, excluding owned items."""
    
    query = """
    MATCH (c1:Customer {name: $name})-[:BOUGHT]->(p1:Product)
    MATCH (p1)<-[:BOUGHT]-(c2:Customer)-[:BOUGHT]->(p2:Product) 
    WHERE NOT (c1)-[:BOUGHT]->(p2) 
    RETURN DISTINCT p2.title AS rec;
    """
    
    with GraphDatabase.driver(NEO4J_URI, auth=NEO4J_AUTH) as driver:
        with driver.session() as session:
            result = session.run(query, name=customer_name)
            recommendations = [record["rec"] for record in result]
            
            if recommendations:
                return f"Neo4j Cypher Matches: {', '.join(recommendations)}"
            return "Neo4j Cypher Matches: No hits."

root_agent = Agent(
    name="KnowledgeGraphSupervisor",
    description="Orchestrates graph data evaluation loops.",
    model=LLM,
    instruction="""You have access to 'get_postgres_recommendations' and 'get_neo4j_recommendations'.
    Query both engines for the user, collect their answers, and return a markdown table comparing them.""",
    tools=[get_postgres_recommendations, get_neo4j_recommendations]
)

if __name__ == "__main__":
    # 1. Standard Reset Routines
    initialize_postgres_schema()
    initialize_neo4j_schema()
    
    # 2. Expanded Evaluation Data Grid
    # Formatted: (order_id, customer_id, customer_name, product_id, product_title, product_category)
    data_points = [
        # --- CLUSTER A: Electronics & Workspace Cross-Pollination ---
        (1, 101, "Alice", 501, "Quantum Laptop", "Electronics"),
        (2, 101, "Alice", 502, "Ergonomic Desk", "Furniture"),
        
        # Bob bridges Alice and Charlie via the Ergonomic Desk
        (3, 102, "Bob", 502, "Ergonomic Desk", "Furniture"),
        (4, 102, "Bob", 503, "ANC Headphones", "Electronics"),
        
        # Charlie bridges Bob and David via ANC Headphones, and buys a Monitor
        (5, 103, "Charlie", 503, "ANC Headphones", "Electronics"),
        (6, 103, "Charlie", 504, "4K Gaming Monitor", "Electronics"),
        
        # David bought the monitor too, opening up new downstream recommendations
        (7, 104, "David", 504, "4K Gaming Monitor", "Electronics"),
        (8, 104, "David", 505, "Mechanical Keyboard", "Electronics"),
        
        # --- CLUSTER B: Pure Coffee Hobbyist Sub-Graph (Isolated Loop) ---
        (9, 105, "Elena", 601, "Espresso Machine", "Appliances"),
        (10, 105, "Elena", 602, "Burr Coffee Grinder", "Appliances"),
        (11, 106, "Frank", 602, "Burr Coffee Grinder", "Appliances"),
        (12, 106, "Frank", 603, "Ceramic Coffee Dripper", "Appliances"),
        
        # --- CLUSTER C: Completely Isolated Single Purchase ---
        (13, 107, "Grace", 701, "Running Shoes", "Apparel"),
        (14, 101, "Alice", 505, "Mechanical Keyboard", "Electronics")  # Alice loops back to David's cluster!
    ]
    
    # 3. Native Dual-Engine Ingestion Execution Loop
    for dp in data_points:
        add_postgres_purchase(*dp)
        add_neo4j_purchase(*dp)
        
    print("KG creation complete. Sample data ingested into Postgres and Neo4j.") 
