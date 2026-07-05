

query - What should we recommend to Alice according to both of our database tracks?

MATCH (c:Customer)-[r:BOUGHT]->(p:Product) 
RETURN c, r, p 
LIMIT 50;

Test Query 1 (Cross-Cluster Recommendations)
Question to type: "What should we recommend to Alice based on both database tracks?"

Expected Answer: The agent will execute both database tools and print a markdown table showing ANC Headphones and 4K Gaming Monitor. This proves the multi-step loop works across Alice, Bob, Charlie, and David.

Test Query 2 (Isolated Cluster Check)
Question to type: "What should we recommend to Elena?"

Expected Answer: The agent will return Ceramic Coffee Dripper. This proves the layout successfully keeps the coffee enthusiast cluster separated from the electronics data.

Test Query 3 (Isolated Node Check)
Question to type: "What should we recommend to Grace?"

Expected Answer: The agent will cleanly return that there are no recommendations available. This confirms that isolated graph nodes with unique single purchases do not create false-positive recommendation paths.