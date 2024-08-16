airtel_tigo_inbound = """
<USSDDynMenuRequest>
    <requestId>$requestId</requestId>
    <msisdn>$msisdn</msisdn>
    <sessionId>$sessionId</sessionId>
    <starCode>$starCode</starCode>
    <keyWord>$keyWord</keyWord>
    <featureId>$featureId</featureId>
    <dataSet>
        <param>
            <id>$1</id>
            <value>param1</value>
        </param>
    </dataSet>
    <userData>$subRsp</userData>
    <timeStamp>$timestamp</timeStamp>
</USSDDynMenuRequest>
"""

airtel_tigo_outbound = """
<USSDDynMenuResponse>
    <requestId>$requestId</requestId>
    <msisdn>$msisdn</msisdn>
    <sessionId>48323405</SessionId>
    <starCode>$starCode</starCode>
    <langId>$langId</langId>
    <encodingScheme>$EncScheme</encodingScheme>
    <transferCode>$TransferCode</transferCode>
    <dataSet>
        <param>
            <id>1</id>
            <value>$menuitem1</value>
            <index>$menuindex</index>
            <accessString>$accessString</accessString>
            <rspTag>$rspTag</rspTag>
            <rspFlag>$rspFlag</rspFlag>
            <rspURL>$rspURL</rspURL>
            <appendIndex>$indexflag</appendIndex>
            <default>$isdefaultOption</default>
            <tagSet>
                <$id1>$value1</$id1>
                <$id2>$value2</$id2>
            </tagSet>
        </param>
    </dataset>
    <ErrCode>$errcode</ErrCode>
    <errURL>$errURL</errURL>
    <timeStamp>$timestamp</timeStamp>
</USSDDynMenuResponse>
"""

telecel_inbound = """
<ussd>
    <msisdn>233200000000</msisdn>
    <sessionid>123456</sessionid>
    <type>2</type>
    <msg>msg</msg>
</ussd>
"""

telecel_outbound = """
<ussd>
    <type>2</type>
    <msg>msg</msg>
</ussd>
"""
