import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

public struct Refund: Codable, Equatable, Sendable {
    public let id: String
    public let status: String
    public let orderId: String
    public let amountCents: Int
    enum CodingKeys: String, CodingKey { case id, status, orderId = "order_id", amountCents = "amount_cents" }
    public var isTerminal: Bool { ["SETTLED", "DECLINED", "REJECTED", "FAILED"].contains(status) }
}

public enum RefundError: Error, Equatable {
    case server(status: Int, message: String)
    case timedOut
}

/// Talks to the refund-desk Flask API. The caller supplies the Idempotency-Key so a retried request cannot create a second refund.
public struct RefundClient: Sendable {
    let base: URL
    let session: URLSession
    public init(base: URL, session: URLSession = .shared) { self.base = base; self.session = session }

    private func send(_ req: URLRequest) async throws -> Data {
        let (data, resp) = try await session.data(for: req)
        let code = (resp as? HTTPURLResponse)?.statusCode ?? 0
        guard (200..<300).contains(code) else {
            let msg = (try? JSONSerialization.jsonObject(with: data) as? [String: Any])?["error"] as? String ?? ""
            throw RefundError.server(status: code, message: msg)
        }
        return data
    }

    public func create(orderId: String, amountCents: Int, idempotencyKey: String) async throws -> Refund {
        var req = URLRequest(url: base.appendingPathComponent("refunds"))
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.setValue(idempotencyKey, forHTTPHeaderField: "Idempotency-Key")
        req.httpBody = try JSONSerialization.data(withJSONObject: ["order_id": orderId, "amount_cents": amountCents])
        return try JSONDecoder().decode(Refund.self, from: try await send(req))
    }

    public func get(_ id: String) async throws -> Refund {
        try JSONDecoder().decode(Refund.self, from: try await send(URLRequest(url: base.appendingPathComponent("refunds/\(id)"))))
    }

    /// Polls until the refund reaches a terminal status; gives up with `.timedOut` after `attempts` polls.
    public func awaitTerminal(_ id: String, attempts: Int = 30, interval: Duration = .seconds(1)) async throws -> Refund {
        for _ in 0..<attempts {
            let r = try await get(id)
            if r.isTerminal { return r }
            try await Task.sleep(for: interval)
        }
        throw RefundError.timedOut
    }
}
