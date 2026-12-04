import XCTest
@testable import RefundClient

final class StubProtocol: URLProtocol {
    nonisolated(unsafe) static var handler: ((URLRequest) -> (Int, String))?
    nonisolated(unsafe) static var seen: [URLRequest] = []
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        Self.seen.append(request)
        let (code, body) = Self.handler!(request)
        client?.urlProtocol(self, didReceive: HTTPURLResponse(url: request.url!, statusCode: code, httpVersion: nil, headerFields: nil)!, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(body.utf8)); client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}

final class RefundClientTests: XCTestCase {
    func client() -> RefundClient {
        let cfg = URLSessionConfiguration.ephemeral; cfg.protocolClasses = [StubProtocol.self]; StubProtocol.seen = []
        return RefundClient(base: URL(string: "http://api.test")!, session: URLSession(configuration: cfg))
    }
    func json(_ status: String) -> String { #"{"id":"rf-1","status":"\#(status)","order_id":"o1","amount_cents":2500}"# }

    func testCreateSendsIdempotencyKeyAndDecodesSnakeCase() async throws {
        StubProtocol.handler = { _ in (201, self.json("REQUESTED")) }
        let r = try await client().create(orderId: "o1", amountCents: 2500, idempotencyKey: "key-1")
        XCTAssertEqual(r, Refund(id: "rf-1", status: "REQUESTED", orderId: "o1", amountCents: 2500))
        let req = StubProtocol.seen[0]
        XCTAssertEqual(req.value(forHTTPHeaderField: "Idempotency-Key"), "key-1")
        XCTAssertEqual(req.httpMethod, "POST")
    }

    func testServerErrorSurfacesStatusAndMessage() async {
        StubProtocol.handler = { _ in (409, #"{"error":"Idempotency-Key reused with a different request"}"#) }
        do { _ = try await client().create(orderId: "o1", amountCents: 1, idempotencyKey: "k"); XCTFail("expected throw") }
        catch { XCTAssertEqual(error as? RefundError, .server(status: 409, message: "Idempotency-Key reused with a different request")) }
    }

    func testAwaitTerminalPollsUntilSettled() async throws {
        var n = 0
        StubProtocol.handler = { _ in n += 1; return (200, self.json(n < 3 ? "PROCESSING" : "SETTLED")) }
        let r = try await client().awaitTerminal("rf-1", attempts: 5, interval: .milliseconds(5))
        XCTAssertEqual(r.status, "SETTLED"); XCTAssertEqual(n, 3)
    }

    func testAwaitTerminalTimesOut() async {
        StubProtocol.handler = { _ in (200, self.json("PROCESSING")) }
        do { _ = try await client().awaitTerminal("rf-1", attempts: 2, interval: .milliseconds(1)); XCTFail() }
        catch { XCTAssertEqual(error as? RefundError, .timedOut) }
    }
}
