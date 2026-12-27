# ClariX Simulated Business Systems

Two **independent simulated Flask + SQLAlchemy REST services** used for local demos and QA testing. Neither service connects to external production APIs, and neither touches `database/clarix.db` or ClariX's `commitments`/`outcomes` tables.

- **Retail / E-commerce:** `demo_companies/ecommerce/retail_system.py` (default DB: `demo_companies/ecommerce/retail_demo.db`)
- **Food Delivery:** `demo_companies/food_delivery/food_delivery_system.py` (default DB: `demo_companies/food_delivery/food_delivery_demo.db`)

> All endpoints require a positive integer `company_id` passed via query param (`?company_id=1`), header (`X-Company-Id: 1`), or JSON body (`{"company_id": 1}`). Requests for another company's order return `403`. Missing orders return `404`. Invalid inputs return `400`.

---

## 1. Retail / E-commerce API (`create_retail_app`)

### Seeded Sample Data
| `company_id` | `order_ref` | Item | Total | Status | Delivery | Notes |
|---|---|---|---|---|---|---|
| `1` (`acme_retail`) | `RET-1001` | Noise-Cancelling Headset (qty 1) | \$120.00 | `delivered` | `delivered` | Delivered on time |
| `1` (`acme_retail`) | `RET-1002` | Mechanical Keyboard (qty 2) | \$180.00 | `shipped` | `delayed` | Shipment delayed |
| `1` (`acme_retail`) | `RET-1003` | LED Desk Lamp (qty 1) | \$45.00 | `refunded` | `delivered` | Delivered late; full \$45 refund completed |
| `99` (`other_retail`) | `RET-9001` | Other Store Mug (qty 1) | \$25.00 | `delivered` | `delivered` | Isolation check record |

### Endpoints
| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Service health check |
| `GET` | `/api/retail/orders` | List orders for `company_id` (optional `customer_ref`, `status`) |
| `GET` | `/api/retail/orders/<order_ref>` | Full order lookup with replacements, refunds, and `evidence` |
| `GET` | `/api/retail/orders/<order_ref>/delivery` | Delivery status, carrier, tracking events, and `evidence` |
| `POST` | `/api/retail/orders/<order_ref>/replacements` | Create replacement (`reason`, optional `quantity`, `status`) |
| `GET` | `/api/retail/orders/<order_ref>/replacements` | List replacements + latest `evidence` |
| `POST` | `/api/retail/orders/<order_ref>/refunds` | Record refund (`amount`, `reason`, optional `status`) |
| `GET` | `/api/retail/orders/<order_ref>/refunds` | List refunds + latest `evidence` |
| `GET` | `/api/retail/orders/<order_ref>/evidence?action=delivery\|refund\|replacement` | Direct `BusinessEvidence`-compatible JSON |

---

## 2. Food Delivery API (`create_food_delivery_app`)

### Seeded Sample Data
| `company_id` | `order_ref` | Restaurant | Total | Status | Delivery | Items |
|---|---|---|---|---|---|---|
| `2` (`quickbite_food`) | `FD-2001` | Spice Garden | \$34.00 | `preparing` | `preparing` | `ITEM-1` Paneer Bowl (\$18), `ITEM-2` Garlic Naan ×2 (\$8), `ITEM-3` Mango Lassi (\$8) |
| `2` (`quickbite_food`) | `FD-2002` | Noodle House | \$28.00 | `delivered` | `delivered` | `ITEM-1` Ramen Bowl (\$20), `ITEM-2` Gyoza (\$8) — delivered 20 min late |
| `98` (`other_food`) | `FD-9001` | Other Bistro | \$19.00 | `delivered` | `delivered` | Isolation check record |

### Endpoints
| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Service health check |
| `GET` | `/api/food/orders` | List orders for `company_id` (optional `customer_ref`, `status`) |
| `GET` | `/api/food/orders/<order_ref>` | Order lookup with items, cancellations, refunds, and `evidence` |
| `GET` | `/api/food/orders/<order_ref>/delivery` | Delivery status, courier, timeline events, and `evidence` |
| `POST` | `/api/food/orders/<order_ref>/items/<item_ref>/cancel` | Cancel an order item (`reason`); blocked with `409` if already cancelled or delivered |
| `POST` | `/api/food/orders/<order_ref>/refunds` | Record refund (`amount`, `reason`, optional `status`) |
| `GET` | `/api/food/orders/<order_ref>/refunds` | List refunds + latest `evidence` |
| `GET` | `/api/food/orders/<order_ref>/evidence?action=delivery\|refund\|cancellation` | Direct `BusinessEvidence`-compatible JSON |

---

## 3. `EvidenceProvider`-Compatible Response Contract

Every `evidence` payload (and `/evidence` endpoint response) uses the exact fields of `clarix.outcomes.outcome_verifier.BusinessEvidence`:

```json
{
  "source": "retail_ecommerce_api",
  "observed_status": "completed",
  "completed_at": "2026-12-26T15:30:00Z",
  "expected_value": 45.0,
  "actual_value": 45.0,
  "reference_id": "RRF-1003-1",
  "verification_method": "automated_check",
  "confidence_score": 0.95,
  "details": {
    "record_type": "refund",
    "order_ref": "RET-1003",
    "refund_status": "completed"
  }
}
```

A future `EvidenceProvider` adapter can call `/evidence`, parse `completed_at` into a timezone-aware UTC `datetime`, instantiate `BusinessEvidence(**payload)`, and pass it to `clarix.outcomes.outcome_verifier.verify_commitment()`.
