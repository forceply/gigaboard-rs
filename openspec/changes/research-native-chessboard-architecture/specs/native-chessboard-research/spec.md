## ADDED Requirements

### Requirement: Framework-neutral evidence
The research SHALL compare credible existing Rust chessboard components,
applications including Brett, and native UI/rendering/accessibility approaches
without selecting a toolkit before independent review and owner approval.

#### Scenario: Candidate discovery
- **WHEN** a project or toolkit is considered
- **THEN** its immutable revision/version, license, provenance and supported capabilities SHALL be recorded with evidence and limitations.

### Requirement: Actual behavioral and visual comparison
Research SHALL establish equivalent reference positions, controlled chess actions,
visual hierarchy, responsive geometry and accessible keyboard/touch/AT behavior
using an exact GigaBoard JS reference and the published GigaChess Rust contract.

#### Scenario: Comparable operation
- **WHEN** a candidate is evaluated for a board operation
- **THEN** correctness and state/interaction parity SHALL be established before timing, and framework-specific limitations or unavailable physical accessibility evidence SHALL be reported.

### Requirement: Upstream ownership and lawful evidence
The project SHALL preserve GigaChess Rust as the proposed chess semantics owner
and SHALL NOT duplicate PGN or chess rules, inspect restricted source,
redistribute proprietary data, or import source without attribution/provenance review.

#### Scenario: Implementation decision
- **WHEN** the research is independently reviewed
- **THEN** a separate owner approval SHALL be required for production implementation or framework selection, while the current owner-authorized experimental prototypes may use exact published GigaChess and isolated toolkit dependencies, and no package publication or marketing/catalog listing SHALL be performed in this research change.
