// swift-tools-version:5.9
import PackageDescription
let package = Package(
    name: "RefundClient",
    platforms: [.iOS(.v16), .macOS(.v13)],
    products: [.library(name: "RefundClient", targets: ["RefundClient"])],
    targets: [
        .target(name: "RefundClient"),
        .testTarget(name: "RefundClientTests", dependencies: ["RefundClient"]),
    ]
)
