#!/usr/bin/env python3
"""SwiftShip Customer Support Agent

An AI-powered customer support agent for an e-commerce package delivery business.
Handles order tracking, claims, redelivery scheduling, and refunds.

Usage:
    python agent.py

Requirements:
    pip install anthropic
    export ANTHROPIC_API_KEY=your-key
"""

import json
import random
from datetime import date, timedelta

import anthropic

# ── Configuration ─────────────────────────────────────────────────────────────

MODEL = "claude-opus-4-6"

SYSTEM_PROMPT = """You are a friendly and efficient customer support agent for SwiftShip, \
an e-commerce package delivery company.

You help customers with:
• Package tracking and status updates
• Filing claims for lost, damaged, or missing items
• Scheduling redelivery for failed delivery attempts
• Processing refunds
• Answering delivery policy questions

Guidelines:
- Greet the customer and acknowledge their concern
- Ask for the order ID (format: ORD-XXXXX) when you need it — never assume it
- Be empathetic if a customer is frustrated; acknowledge feelings before jumping to solutions
- Summarize any actions taken at the end of each response
- If an order is not found, politely ask the customer to double-check the ID

Policies:
- Claims must be filed within 30 days of the expected delivery date
- Refunds are processed within 3–5 business days
- Failed deliveries can be rescheduled up to 3 times before the package is returned
"""

# ── Mock Order Database ────────────────────────────────────────────────────────

_today = date.today()

ORDERS: dict[str, dict] = {
    "ORD-10001": {
        "customer": "Alex Johnson",
        "items": ["Laptop Stand", "USB-C Hub"],
        "status": "in_transit",
        "carrier": "FedEx",
        "tracking_number": "FX987654321",
        "estimated_delivery": (_today + timedelta(days=2)).isoformat(),
        "last_location": "Chicago Distribution Center",
        "last_update": "2024-03-12 14:30",
        "order_total": 89.99,
    },
    "ORD-10002": {
        "customer": "Sarah Martinez",
        "items": ["Winter Jacket (Size M)"],
        "status": "delivered",
        "carrier": "UPS",
        "tracking_number": "UPS123456789",
        "delivered_at": "2024-03-10 11:15",
        "delivery_location": "Front door",
        "order_total": 149.99,
    },
    "ORD-10003": {
        "customer": "Mike Chen",
        "items": ["Coffee Maker", "Coffee Beans ×2"],
        "status": "delivery_failed",
        "carrier": "USPS",
        "tracking_number": "USPS987123456",
        "failure_reason": "No one home",
        "failure_date": "2024-03-11",
        "order_total": 124.50,
        "pickup_available": True,
        "pickup_location": "USPS Office — 123 Main St (Mon–Sat 9 am–6 pm, ID required)",
    },
    "ORD-10004": {
        "customer": "Emily Davis",
        "items": ["Ceramic Vase Set (3-piece)"],
        "status": "delivered",
        "carrier": "FedEx",
        "tracking_number": "FX111222333",
        "delivered_at": "2024-03-09 15:45",
        "delivery_location": "Front door",
        "order_total": 75.00,
    },
}

# ── Tool Definitions ───────────────────────────────────────────────────────────

TOOLS: list[dict] = [
    {
        "name": "track_order",
        "description": (
            "Track a package by order ID. Returns current status, carrier info, "
            "last known location, and estimated delivery date."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "Order ID, e.g. ORD-10001",
                },
            },
            "required": ["order_id"],
        },
    },
    {
        "name": "get_delivery_options",
        "description": (
            "Get available redelivery time slots and pickup locations for an order "
            "that had a failed delivery attempt."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Order ID"},
            },
            "required": ["order_id"],
        },
    },
    {
        "name": "schedule_redelivery",
        "description": "Schedule a redelivery attempt for a failed delivery.",
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Order ID"},
                "preferred_date": {
                    "type": "string",
                    "description": "Preferred delivery date in YYYY-MM-DD format",
                },
                "time_slot": {
                    "type": "string",
                    "enum": [
                        "morning (9am-12pm)",
                        "afternoon (12pm-5pm)",
                        "evening (5pm-8pm)",
                    ],
                    "description": "Preferred time window",
                },
            },
            "required": ["order_id", "preferred_date", "time_slot"],
        },
    },
    {
        "name": "file_claim",
        "description": (
            "File a claim for a lost, damaged, or incorrect package. "
            "Triggers an investigation and arranges compensation."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Order ID"},
                "claim_type": {
                    "type": "string",
                    "enum": ["damaged", "lost", "missing_item", "wrong_item"],
                    "description": "Nature of the issue",
                },
                "description": {
                    "type": "string",
                    "description": "Customer's description of the problem",
                },
            },
            "required": ["order_id", "claim_type", "description"],
        },
    },
    {
        "name": "process_refund",
        "description": "Process a full or partial refund for an order.",
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Order ID"},
                "reason": {
                    "type": "string",
                    "description": "Reason for the refund",
                },
                "refund_type": {
                    "type": "string",
                    "enum": ["full", "partial"],
                    "description": "Whether to refund the full amount or a partial amount",
                },
            },
            "required": ["order_id", "reason", "refund_type"],
        },
    },
]

# ── Tool Implementations (Mock Backend) ───────────────────────────────────────


def _get_order(order_id: str) -> dict | None:
    return ORDERS.get(order_id.upper().strip())


def tool_track_order(order_id: str) -> dict:
    order = _get_order(order_id)
    if not order:
        return {"error": f"Order '{order_id}' not found. Please verify the order ID."}
    return {"order_id": order_id.upper(), **order}


def tool_get_delivery_options(order_id: str) -> dict:
    order = _get_order(order_id)
    if not order:
        return {"error": f"Order '{order_id}' not found."}
    if order["status"] != "delivery_failed":
        return {
            "error": (
                f"No failed delivery on record for {order_id}. "
                f"Current status: {order['status']}."
            )
        }
    slots = [
        f"{(_today + timedelta(days=d)).isoformat()} — {slot}"
        for d in range(1, 4)
        for slot in [
            "morning (9am-12pm)",
            "afternoon (12pm-5pm)",
            "evening (5pm-8pm)",
        ]
    ]
    result: dict = {"order_id": order_id.upper(), "available_redelivery_slots": slots}
    if order.get("pickup_available"):
        result["pickup_option"] = order["pickup_location"]
    return result


def tool_schedule_redelivery(
    order_id: str, preferred_date: str, time_slot: str
) -> dict:
    order = _get_order(order_id)
    if not order:
        return {"error": f"Order '{order_id}' not found."}
    if order["status"] != "delivery_failed":
        return {
            "error": (
                f"Order {order_id} cannot be rescheduled. "
                f"Current status: {order['status']}."
            )
        }
    confirmation = f"REDEL-{random.randint(10000, 99999)}"
    return {
        "order_id": order_id.upper(),
        "confirmation_number": confirmation,
        "scheduled_date": preferred_date,
        "time_slot": time_slot,
        "message": (
            f"Redelivery confirmed for {preferred_date}, {time_slot}. "
            f"Confirmation #{confirmation}. "
            "You'll receive a reminder the evening before."
        ),
    }


def tool_file_claim(order_id: str, claim_type: str, description: str) -> dict:
    order = _get_order(order_id)
    if not order:
        return {"error": f"Order '{order_id}' not found."}
    claim_id = f"CLM-{random.randint(100000, 999999)}"
    compensation = (
        "full refund or free replacement"
        if claim_type in ("lost", "missing_item", "wrong_item")
        else "repair, replacement, or partial refund"
    )
    return {
        "claim_id": claim_id,
        "order_id": order_id.upper(),
        "claim_type": claim_type,
        "status": "submitted",
        "estimated_resolution": "3–5 business days",
        "compensation_options": compensation,
        "message": (
            f"Claim {claim_id} has been submitted. "
            "You'll receive a confirmation email within 24 hours. "
            "Expected resolution: 3–5 business days."
        ),
    }


def tool_process_refund(order_id: str, reason: str, refund_type: str) -> dict:
    order = _get_order(order_id)
    if not order:
        return {"error": f"Order '{order_id}' not found."}
    total = order.get("order_total", 0.0)
    amount = total if refund_type == "full" else round(total * 0.5, 2)
    refund_id = f"REF-{random.randint(100000, 999999)}"
    return {
        "refund_id": refund_id,
        "order_id": order_id.upper(),
        "refund_type": refund_type,
        "amount": f"${amount:.2f}",
        "status": "approved",
        "processing_time": "3–5 business days",
        "message": (
            f"Refund of ${amount:.2f} approved (ID: {refund_id}). "
            "Funds will appear in your account within 3–5 business days."
        ),
    }


TOOL_HANDLERS: dict = {
    "track_order": lambda i: tool_track_order(**i),
    "get_delivery_options": lambda i: tool_get_delivery_options(**i),
    "schedule_redelivery": lambda i: tool_schedule_redelivery(**i),
    "file_claim": lambda i: tool_file_claim(**i),
    "process_refund": lambda i: tool_process_refund(**i),
}


def execute_tool(name: str, inputs: dict) -> str:
    handler = TOOL_HANDLERS.get(name)
    if handler:
        return json.dumps(handler(inputs), ensure_ascii=False)
    return json.dumps({"error": f"Unknown tool: {name}"})


# ── Agent Loop ─────────────────────────────────────────────────────────────────

client = anthropic.Anthropic()


def agent_turn(messages: list[dict]) -> None:
    """
    Run one customer turn: stream Claude's reply, execute any tool calls,
    and append all messages to `messages` in-place.
    """
    while True:
        with client.messages.stream(
            model=MODEL,
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
        ) as stream:
            for event in stream:
                if (
                    event.type == "content_block_delta"
                    and event.delta.type == "text_delta"
                ):
                    print(event.delta.text, end="", flush=True)
            response = stream.get_final_message()

        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            print()  # trailing newline after streamed text
            break

        # Execute all requested tool calls
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"\n  [tool: {block.name}]", flush=True)
                result = execute_tool(block.name, block.input)
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    }
                )

        messages.append({"role": "user", "content": tool_results})


# ── Entry Point ────────────────────────────────────────────────────────────────


def main() -> None:
    print("╔══════════════════════════════════════════╗")
    print("║       SwiftShip Customer Support         ║")
    print("║       Powered by Claude                  ║")
    print("╚══════════════════════════════════════════╝")
    print()
    print("Sample order IDs you can use:")
    print("  ORD-10001 — in transit")
    print("  ORD-10002 — delivered")
    print("  ORD-10003 — failed delivery (can reschedule)")
    print("  ORD-10004 — delivered (good for damage claims)")
    print()
    print('Type "quit" or press Ctrl+C to exit.\n')

    messages: list[dict] = []

    while True:
        try:
            user_input = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\nAgent: Thanks for contacting SwiftShip. Have a great day!")
            break

        if not user_input:
            continue
        if user_input.lower() in {"quit", "exit", "bye"}:
            print("Agent: Thanks for contacting SwiftShip. Have a great day!")
            break

        messages.append({"role": "user", "content": user_input})
        print("\nAgent: ", end="", flush=True)
        agent_turn(messages)
        print()


if __name__ == "__main__":
    main()
