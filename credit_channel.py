"""Bounded item channel and deterministic asyncio handoff exercise."""
import asyncio
import json

async def demonstration(capacity=2, total=5):
    if type(capacity) is not int or capacity < 1:
        raise ValueError("positive integer capacity required")
    if type(total) is not int or total <= capacity:
        raise ValueError("total must exceed capacity")
    queue = asyncio.Queue(maxsize=capacity)
    reached_full = asyncio.Event()
    trace = []
    received = []

    async def producer():
        for item in range(total):
            if queue.full() and not reached_full.is_set():
                trace.append({"event": "producer_waiting", "size": queue.qsize()})
                reached_full.set()
            await queue.put(item)
            trace.append({"event": "put", "item": item, "size": queue.qsize()})

    async def consumer():
        await reached_full.wait()
        for _ in range(total):
            item = await queue.get()
            received.append(item)
            trace.append({"event": "get", "item": item, "size": queue.qsize()})
            queue.task_done()

    async with asyncio.TaskGroup() as group:
        group.create_task(producer())
        group.create_task(consumer())
    await queue.join()
    return {"capacity": capacity, "received": received, "trace": trace,
            "peak": max(row["size"] for row in trace), "remaining": queue.qsize()}

if __name__ == "__main__":
    print(json.dumps(asyncio.run(demonstration())))
