package refunddesk

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider
import software.amazon.awssdk.http.urlconnection.UrlConnectionHttpClient
import software.amazon.awssdk.regions.Region
import software.amazon.awssdk.services.dynamodb.DynamoDbClient
import software.amazon.awssdk.services.dynamodb.model.AttributeValue
import software.amazon.awssdk.services.dynamodb.model.ConditionalCheckFailedException
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest
import software.amazon.awssdk.services.sfn.SfnClient
import software.amazon.awssdk.services.sfn.model.SendTaskFailureRequest
import software.amazon.awssdk.services.sfn.model.SendTaskSuccessRequest
import software.amazon.awssdk.services.sfn.model.TaskDoesNotExistException
import software.amazon.awssdk.services.sqs.SqsClient
import software.amazon.awssdk.services.sqs.model.DeleteMessageRequest
import software.amazon.awssdk.services.sqs.model.ReceiveMessageRequest
import java.net.URI

/** Minimal JSON field extraction so the worker needs no JSON dependency: values are flat strings/numbers. */
fun field(json: String, name: String): String? =
    Regex("\"$name\"\\s*:\\s*(\"((?:[^\"\\\\]|\\\\.)*)\"|[-0-9.]+)").find(json)?.let { it.groupValues[2].ifEmpty { it.groupValues[1] } }

fun main() {
    val endpoint = URI(System.getenv("AWS_ENDPOINT") ?: "http://localhost:4566")
    val creds = StaticCredentialsProvider.create(AwsBasicCredentials.create("test", "test"))
    fun <B : software.amazon.awssdk.awscore.client.builder.AwsClientBuilder<B, *>> B.cfg() =
        endpointOverride(endpoint).region(Region.US_EAST_1).credentialsProvider(creds)
    val http = UrlConnectionHttpClient.builder()
    val sqs = SqsClient.builder().cfg().httpClientBuilder(http).build()
    val ddb = DynamoDbClient.builder().cfg().httpClientBuilder(http).build()
    val sfn = SfnClient.builder().cfg().httpClientBuilder(http).build()
    val queue = System.getenv("PAYMENTS_QUEUE_URL") ?: error("PAYMENTS_QUEUE_URL not set")
    val table = System.getenv("REFUNDS_TABLE") ?: "refunds"
    println("worker ready")
    while (true) {
        val msgs = sqs.receiveMessage(ReceiveMessageRequest.builder().queueUrl(queue).waitTimeSeconds(2).maxNumberOfMessages(5).build()).messages()
        for (m in msgs) {
            val id = field(m.body(), "refund_id"); val amount = field(m.body(), "amount_cents")?.toLong(); val token = field(m.body(), "task_token")
            if (id == null || amount == null || token == null) continue          // poison message: leave it so redrive moves it to the DLQ
            val outcome = decide(amount)
            try {
                ddb.updateItem(UpdateItemRequest.builder().tableName(table).key(mapOf("pk" to AttributeValue.fromS(id)))
                    .updateExpression("SET #s = :new").conditionExpression("#s = :processing")
                    .expressionAttributeNames(mapOf("#s" to "status"))
                    .expressionAttributeValues(mapOf(":new" to AttributeValue.fromS(outcome.name), ":processing" to AttributeValue.fromS("PROCESSING"))).build())
            } catch (e: ConditionalCheckFailedException) { /* redelivery: already settled, still ack the task and the message */ }
            try {
                sfn.sendTaskSuccess(SendTaskSuccessRequest.builder().taskToken(token).output("{\"outcome\":\"${outcome.name}\"}").build())
            } catch (e: TaskDoesNotExistException) { /* execution already timed out or finished */ }
            sqs.deleteMessage(DeleteMessageRequest.builder().queueUrl(queue).receiptHandle(m.receiptHandle()).build())
            println("processed $id -> $outcome")
        }
    }
}
