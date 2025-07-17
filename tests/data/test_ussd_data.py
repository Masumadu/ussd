class UssdTestData:
    def mtn_callback(
        self, session_id="string", phone="233240000000", msg_type="1", msg="1"
    ):
        return {
            "subscriptionId": "string",
            "msisdn": phone,
            "sessionId": session_id,
            "messageType": msg_type,
            "imsi": "string",
            "ussdString": msg,
            "cellId": "string",
            "language": "string",
            "serviceCode": "string",
            "externalSessionId": "string",
        }
