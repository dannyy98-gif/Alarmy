# iOS App (pending)

Holding off on scaffolding this until full Xcode.app is installed locally
(only Command Line Tools are currently present, which can't build/run the
iOS Simulator or app targets). See `../docs/PLAN.md` for the intended
architecture: native Swift/SwiftUI, Critical Alerts entitlement for the
wake-alarm path, role-based Patient/Caregiver views.

Once Xcode.app is installed, next step is generating the project via
XcodeGen (`brew install xcodegen`) from a `project.yml` so the project file
stays diff-friendly in git.
