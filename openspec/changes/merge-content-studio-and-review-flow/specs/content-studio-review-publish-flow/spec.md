## ADDED Requirements

### Requirement: One workspace has exactly one brand
The system MUST reject creating a second BrandKit whose scope is the same workspace, and the brand-and-product page MUST show that single workspace brand above the product list.

#### Scenario: First workspace brand is created
- **WHEN** an authorized user creates a brand for a workspace that has none
- **THEN** the page shows it as the only brand and links its configuration to the existing BrandKit editor

#### Scenario: A second workspace brand is created
- **WHEN** an authorized user creates a brand for a workspace that already has one
- **THEN** the API rejects the request and the page still shows the original brand

### Requirement: Studio merges topic, content and script into one flow
The studio MUST present topic, content and script as steps of one flow that the user can move back to, and the standalone `/content/topic`, `/content/article` and `/content/script` routes MUST redirect to the matching studio step.

#### Scenario: User opens a retired route
- **WHEN** a user opens `/content/topic`, `/content/article` or `/content/script`
- **THEN** the browser lands on the studio at the corresponding step and no standalone page remains

#### Scenario: User steps back
- **WHEN** a user is on the content or script step and chooses an earlier step
- **THEN** the studio shows that earlier step with the work already produced in this flow

### Requirement: Generated images enter review as creations
The system MUST create one Creation when an image generation job completes, and that Creation MUST be the only object the existing review batch and publishing job accept for the image.

#### Scenario: Image job completes
- **WHEN** an image generation job reaches the completed state
- **THEN** the system registers the image asset and creates one Creation that references it, and the image appears in the review center

#### Scenario: Reviewed image is approved
- **WHEN** the review batch containing that Creation is submitted and approved
- **THEN** the existing publishing flow creates one publishing job for it and the image appears in the publishing center

### Requirement: Knowledge and studio import from the asset library
The knowledge page and each studio step MUST let the user import items from the asset library through the existing DAM candidate endpoint. A document imported into the knowledge base MUST have its text read through the existing DAM reference endpoint. Neither import MAY add an endpoint, and a reference MUST NOT itself be treated as a knowledge item.

#### Scenario: Knowledge import
- **WHEN** an authorized user picks asset-library items on the knowledge page
- **THEN** the system reads them through the existing candidate endpoint and creates knowledge items that cite their source

#### Scenario: Studio import
- **WHEN** an authorized user imports from the knowledge base or the asset library inside a studio step
- **THEN** the selected text is appended to that step's context and no new endpoint is introduced

### Requirement: Publishing center returns finished content
The publishing center MUST offer two separate actions on a finished item: send to the asset library, or send to the knowledge base. Sending to the knowledge base MUST also project one copy to the asset library in the same transaction. Sending to the asset library MUST NOT write a knowledge item.

#### Scenario: Send to the asset library
- **WHEN** an authorized user sends a finished item to the asset library
- **THEN** the system creates one DAM upload task whose bytes come from the existing server-side resource, and no knowledge item is written

#### Scenario: Send to the knowledge base
- **WHEN** an authorized user sends a finished item to the knowledge base
- **THEN** the system writes one knowledge item and, in the same transaction, projects one copy to the asset library through the same upload-task path

#### Scenario: Projection fails
- **WHEN** the asset-library projection fails during a send to the knowledge base
- **THEN** the transaction rolls back and neither the knowledge item nor the asset-library copy remains
