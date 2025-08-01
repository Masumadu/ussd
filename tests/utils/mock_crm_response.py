from httpx import Response


class MockCrmService:
    def get_customer_data(self, *arg, **kwargs):
        return Response(
            status_code=200,
            json={
                "customer_id": 80469,
                "customer_name": "Boss Mike",
                "deposits": [
                    {
                        "deposit_id": 26527,
                        "product_id": 86,
                        "product_type": "Composite",
                        "product_size": 12,
                        "cost": 0,
                    },
                    {
                        "deposit_id": 26543,
                        "product_id": 118,
                        "product_type": "Steel",
                        "product_size": 3,
                        "cost": 50,
                    },
                ],
                "addresses": [
                    {
                        "area": "",
                        "street": "",
                        "district": "",
                        "region": "",
                        "id": 80472,
                        "digital_address": "GPS 8906",
                    },
                    {
                        "area": "",
                        "street": "",
                        "district": "",
                        "region": "",
                        "id": 80072,
                        "digital_address": "GPS 83006",
                    },
                ],
            },
        )

    def get_customer_data_no_deposit(self, *arg, **kwargs):
        return Response(
            status_code=200,
            json={
                "customer_id": 80469,
                "customer_name": "Boss Mike",
                "addresses": [
                    {
                        "area": "",
                        "street": "",
                        "district": "",
                        "region": "",
                        "id": 80472,
                        "digital_address": "GPS 8906",
                    }
                ],
            },
        )

    def get_customer_data_single_deposit_address(self, *arg, **kwargs):
        return Response(
            status_code=200,
            json={
                "customer_id": 80469,
                "customer_name": "Boss Mike",
                "deposits": [
                    {
                        "deposit_id": 26527,
                        "product_id": 86,
                        "product_type": "Composite",
                        "product_size": 12,
                        "cost": 0,
                    }
                ],
                "addresses": [
                    {
                        "area": "",
                        "street": "",
                        "district": "",
                        "region": "",
                        "id": 80472,
                        "digital_address": "GPS 8906",
                    }
                ],
            },
        )

    def get_customer_data_single_address_mulitple_deposit(self, *arg, **kwargs):
        return Response(
            status_code=200,
            json={
                "customer_id": 80469,
                "customer_name": "Boss Mike",
                "deposits": [
                    {
                        "deposit_id": 26527,
                        "product_id": 86,
                        "product_type": "Composite",
                        "product_size": 12,
                        "cost": 0,
                    },
                    {
                        "deposit_id": 26543,
                        "product_id": 118,
                        "product_type": "Steel",
                        "product_size": 3,
                        "cost": 50,
                    },
                ],
                "addresses": [
                    {
                        "area": "",
                        "street": "",
                        "district": "",
                        "region": "",
                        "id": 80472,
                        "digital_address": "GPS 8906",
                    }
                ],
            },
        )

    def get_customer_data_not_found(self, *arg, **kwargs):
        return Response(status_code=404, json={"detail": "customer not found"})

    def get_lead_data(self, *arg, **kwargs):
        return Response(status_code=200, json={"status": "success", "id": 52539})

    def get_lead_data_not_found(self, *arg, **kwargs):
        return Response(status_code=404, json={"detail": "lead not found"})

    def get_previous_order(self, *arg, **kwargs):
        return Response(
            status_code=200,
            json={
                "number": "S36843",
                "status": "delivered",
                "id": 36843,
                "product_ids": [3, 6],
                "delivery_address": {
                    "id": 80472,
                    "name": "",
                    "area": None,
                    "street": None,
                    "district": None,
                    "region": None,
                    "digital_address": "GPS 8906",
                },
            },
        )

    def get_previous_order_not_found(self, *arg, **kwargs):
        return Response(status_code=404, json={"detail": "order not found"})

    def get_active_order(self, *arg, **kwargs):
        return Response(
            status_code=200,
            json={
                "number": "S36848",
                "status": "completed",
                "id": 36848,
                "product_ids": [6],
                "delivery_address": {
                    "id": 80472,
                    "name": "",
                    "area": None,
                    "street": None,
                    "district": None,
                    "region": None,
                    "digital_address": "GPS 8906",
                },
            },
        )

    def get_active_order_not_found(self, *arg, **kwargs):
        return Response(status_code=404, json={"detail": "order not found"})

    def get_all_product(self, *arg, **kwargs):
        return Response(
            status_code=200,
            json=[
                {
                    "id": 135,
                    "name": "Bottled 10kg cylinder[steel]",
                    "product_type": "Steel",
                    "product_size": 10,
                    "price": 1,
                },
                {
                    "id": 134,
                    "name": "Bottled 31kg Steel",
                    "product_type": "Steel",
                    "product_size": 31,
                    "price": 1,
                },
            ],
        )

    def get_product(self, *arg, **kwargs):
        return Response(
            status_code=200,
            json={
                "id": 135,
                "name": "Bottled 10kg cylinder[steel]",
                "product_type": "Steel",
                "product_size": 10,
                "price": 1,
            },
        )

    def get_equivalent_product(self, *arg, **kwargs):
        return Response(
            status_code=200,
            json=[
                {
                    "id": 1,
                    "name": "Bottled LPG 12kg [Composite]",
                    "product_type": "Composite",
                    "product_size": 12,
                    "price": 210.5,
                },
                {
                    "id": 2,
                    "name": "Bottled LPG 12kg [Steel]",
                    "product_type": "Steel",
                    "product_size": 12,
                    "price": 210.5,
                },
            ],
        )

    def create_lead(self, *args, **kwargs):
        return Response(status_code=200, json={"status": "success", "id": 52705})

    def server_error(self, *arg, **kwargs):
        return Response(status_code=500, json={"detail": "opperation failed"})

    def generic_failure(self, *arg, **kwargs):
        raise Exception("generic failure")
