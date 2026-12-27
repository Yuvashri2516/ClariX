# ClariX Postman API Testing

Contains the Postman v2.1 collection and local environment covering all 17 routes across both simulated business systems (38 requests total: 20 Retail, 18 Food Delivery).

## Files
- `ClariX_Simulated_APIs.postman_collection.json` — Collection v2.1 with `pm.test(...)` status and payload assertions.
- `ClariX_Local.postman_environment.json` — Local base URLs (`127.0.0.1:5001` and `127.0.0.1:5002`) and seeded company/order references.

## Run Locally

Start each simulated service in its own terminal (uses separate SQLite demo DBs, never `clarix/database/clarix.db`):

```powershell
# Terminal 1: Retail / E-commerce (port 5001)
python -c "from demo_companies.ecommerce.retail_system import create_retail_app; create_retail_app().run(host='127.0.0.1', port=5001)"

# Terminal 2: Food Delivery (port 5002)
python -c "from demo_companies.food_delivery.food_delivery_system import create_food_delivery_app; create_food_delivery_app().run(host='127.0.0.1', port=5002)"
```

Import both JSON files into **Postman**, select the **ClariX - Local Simulated APIs** environment, and run the collection with Collection Runner (or with Newman if installed):

```powershell
newman run docs/postman/ClariX_Simulated_APIs.postman_collection.json -e docs/postman/ClariX_Local.postman_environment.json
```

> **Note for repeated runs:** Because `POST` requests mutate the demo SQLite databases (`demo_companies/ecommerce/retail_demo.db` and `demo_companies/food_delivery/food_delivery_demo.db`), delete those two demo files and restart the Flask servers before re-running the collection cleanly.
