import uuid

from httpx import Response


class MockResponse:
    pass


class MockSideEffects:
    def subscribe(self, *args, **kwargs):
        return Response(
            status_code=200,
            json={"data": {"id": str(uuid.uuid4())}, "statusMessage": "success"},
        )
