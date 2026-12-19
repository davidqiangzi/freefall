import Foundation
import Testing
@testable import FreefallCore

@Suite struct ChineseUpdateTests {
    @Test func pinOfferToChineseRelease() throws {
        let json = """
        {"status":"available","tag":"zh-v0.3.1","version":"0.3.1",
         "releases_url":"https://github.com/davidqiangzi/freefall/releases",
         "notes_url":"https://github.com/davidqiangzi/freefall/releases/tag/zh-v0.3.1",
         "asset":{"name":"Freefall-zh-Hans-macOS-arm64.dmg","size":50,"sha256":"\(String(repeating: "b", count: 64))"}}
        """.replacingOccurrences(of: "\n", with: "")
        guard case .available(let offer) = UpdateCheck.parse(Data(json.utf8), current: "0.3.0") else {
            Issue.record("Missing offer")
            return
        }
        #expect(UpdateCheck.chineseOffer(offer))
        for (from, to) in [("zh-v", "v"), ("davidqiangzi", "walidboulanouar"),
                           ("zh-Hans-macOS-arm64", "macOS"), ("0.3.1", "0.3.0")] {
            let raw = json.replacingOccurrences(of: from, with: to)
            if case .available(let other) = UpdateCheck.parse(Data(raw.utf8), current: "0.3.0") {
                #expect(!UpdateCheck.chineseOffer(other))
            }
        }
    }

    @Test func rejectWrongChannelBeforeInstall() {
        let path = URL(fileURLWithPath: "/nonexistent.app")
        #expect(throws: UpdateInstall.Failure.self) {
            try UpdateInstaller.verifyChineseBuild(path, against: path)
        }
    }

    // Optional full-cycle test in a disposable directory, never the live application.
    @Test func exerciseReleaseImage() throws {
        guard let dmg = ProcessInfo.processInfo.environment["FREEFALL_ZH_TEST_IMAGE"] else { return }
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let target = dir.appendingPathComponent("Freefall.app")
        let profile = dir.appendingPathComponent("profile")
        let fm = FileManager.default
        try fm.createDirectory(at: dir, withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: dir) }
        try fm.copyItem(at: URL(fileURLWithPath: "/Applications/Freefall.app"), to: target)
        let old = try #require(UpdateInstaller.bundleInfo(target).version)
        let version = try #require(ProcessInfo.processInfo.environment["FREEFALL_ZH_TEST_VERSION"])
        let installer = UpdateInstaller(profile: profile)
        installer.requireChineseChannel = true
        let staged = try installer.stage(dmg: URL(fileURLWithPath: dmg), runningApp: target,
                                         expectedVersion: version, manifestTeamID: nil)
        try installer.install(staged, runningApp: target)
        try UpdateInstaller.verifyChineseBuild(target, against: installer.previousApp)
        #expect(UpdateInstaller.bundleInfo(target).version == version)
        #expect(UpdateInstaller.bundleInfo(installer.previousApp).version == old)
        installer.recordLaunch(version: version)
        #expect(installer.recordBrain(ok: true, version: version) == .confirmed)
        #expect(installer.load()?.healthy == true)
    }
}
