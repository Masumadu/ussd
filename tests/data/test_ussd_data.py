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

    def telecel_callback(
        self, session_id="string", phone="233200000000", msg_type="1", msg="1"
    ):
        return f"""
            <ussd>
                <msisdn>{phone}</msisdn>
                <sessionid>{session_id}</sessionid>
                <type>{msg_type}</type>
                <msg>{msg}</msg>
            </ussd>
        """

    def airteltigo_callback(
        self, session_id="string", phone="233270000000", msg_type="1", msg="1"
    ):
        return f"""
            <USSDDynMenuRequest>
                <requestId>$requestId</requestId>
                <msisdn>{phone}</msisdn>
                <timeStamp>$timestamp</timeStamp>
                <starCode>{msg}</starCode>
                <keyWord>$keyWord</keyWord>
                <featureId>$featureId</featureId>
                <dataSet>
                    <param>
                        <id>$1</id>
                        <value>{msg}</value>
                    </param>
                </dataSet>
                <userData>{msg}</userData>
                <sessionId>{session_id}</sessionId>
            </USSDDynMenuRequest>
        """
