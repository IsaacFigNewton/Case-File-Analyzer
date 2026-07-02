Note that implementation for only the first LLM call has been completed.
The decision, prompt enrichment, and EventSequence parsing stages are only partially complete and are thus not currently used.

```mermaid
flowchart TD
  %% Layout direction & sections: Schemas, plain text & corpora | LLM Parsing | Completeness checks & loops | Event parsing & resolution | Ontology/resources | Output

  %% --------------------
  %% Schemas, plain text & corpora
  %% --------------------
  subgraph SchemasAndLexicons["Schemas, Corpora"]
    direction TB
    CasefileSchema["Casefile JSON schema"]
    EventSequenceSchema["EventSequence schema"]
    
    AlignEntityReference["AlignEntityReference"]
    
    PlainText["Plaintext case file corpus"]
    FrameNet["FrameNet"]
  end

  %% --------------------
  %% LLM parsing stages
  %% --------------------
  subgraph Parsing["LLM parsing"]
    direction TB
    LLM1["LLM Call 1 - Entity & count extraction"]
    ParsedCasefile["Parsed CaseFile"]
    LLM2["LLM Call 2 - Parse event sequence"]
    ParsedEventSequence["Parsed EventSequence"]
  end

  %% connections from Schemas & Lexicons into parsing
  CasefileSchema --> LLM1
  PlainText --> LLM1
  EventSequenceSchema --> LLM2
  LLM1 --> ParsedCasefile
  LLM2 --> ParsedEventSequence
  ParsedCasefile --> LLM2

  %% --------------------
  %% Extracted entities
  %% --------------------
  subgraph Resources["Extracted entities"]
    direction TB
    Suspects["Suspects"]
    Victims["Victims"]
    Weapons["Weapons"]
    Tools["Tools"]
  end

  ParsedCasefile --> Suspects
  ParsedCasefile --> Victims
  ParsedCasefile --> Weapons
  ParsedCasefile --> Tools

  %% --------------------
  %% Parse validation loops
  %% --------------------
  subgraph Completeness["Parse validation"]
    direction TB
    CaseFileCompletenessCheck{"All weapons/tools/suspects/victims accounted for?"}
    CasefileMissingEntityDescriptions["Prompt: types of entities missing from parsed CaseFile"]
    RepeatLLM1["Repeat Casefile parsing — ask LLM to insert missing entities"]
    EventSequenceCompletenessCheck{"All weapons/tools/suspects/victims accounted for in events?"}
    MissingEventSequenceEntityDescriptions["Prompt: descriptions of entities missing from parsed EventSequence"]
    RepeatLLM2["Repeat event-sequence parsing — insert missing events"]
  end

  ParsedCasefile --> CaseFileCompletenessCheck
  ParsedCasefile --> CasefileMissingEntityDescriptions
  ParsedCasefile --> MissingEventSequenceEntityDescriptions

  CaseFileCompletenessCheck -- Yes --> LLM2
  CaseFileCompletenessCheck -- No --> RepeatLLM1
  RepeatLLM1 --> CasefileMissingEntityDescriptions
  CasefileMissingEntityDescriptions --> LLM1

  ParsedEventSequence --> EventSequenceCompletenessCheck
  EventSequenceCompletenessCheck -- Yes --> EventList
  EventSequenceCompletenessCheck -- No --> RepeatLLM2
  RepeatLLM2 --> MissingEventSequenceEntityDescriptions
  MissingEventSequenceEntityDescriptions --> LLM2

  %% --------------------
  %% EventSequence Frame Alignment
  %% --------------------
  subgraph EventParsing["Frame alignment"]
    direction TB
    EventList["For each event in the sequence..."]
    Event["Event"]
    Frame["Event frame"]
    AgentRole["Agent entity ID"]
    PatientRole["Patient entity ID"]
    ThemeRole["Other entity IDs"]
    ResolvedFrame["FrameNet frame class for parsed frame"]
    ResolvedAgent["Resolved agent"]
    ResolvedPatient["Resolved patient"]
    ResolvedTheme["Resolved objects"]
    ResolvedEvent["Resolved event object"]
  end

  ParsedEventSequence --> EventList
  EventList --> Event
  Event --> Frame
  Event --> AgentRole
  Event --> PatientRole
  Event --> ThemeRole

  AlignEntityReference --> ResolvedFrame
  AlignEntityReference --> ResolvedAgent
  AlignEntityReference --> ResolvedPatient
  AlignEntityReference --> ResolvedTheme

  Frame --> ResolvedFrame
  AgentRole --> ResolvedAgent
  PatientRole --> ResolvedPatient
  ThemeRole --> ResolvedTheme

  %% --------------------
  %% Ontology / resources feed resolution
  %% --------------------
  FrameNet --> ResolvedFrame
  Suspects --> ResolvedAgent
  Victims --> ResolvedPatient
  Weapons --> ResolvedTheme
  Tools --> ResolvedTheme

  %% --------------------
  %% Reconstructed/resolved event object (output)
  %% --------------------
  ResolvedFrame --> ResolvedEvent
  ResolvedAgent --> ResolvedEvent
  ResolvedPatient --> ResolvedEvent
  ResolvedTheme --> ResolvedEvent

  %% --------------------
  %% Styling (all text black)
  %% --------------------
  classDef llmStage fill:#f3fafe,stroke:#2b7cff,color:#000;
  classDef process  fill:#fbf7e6,stroke:#c08f00,color:#000;
  classDef data     fill:#eef7ea,stroke:#1e8f3e,color:#000;
  classDef resource fill:#fff4f4,stroke:#c0392b,color:#000;
  classDef decision fill:#fff8e6,stroke:#6f42c1,color:#000;

  class LLM1,LLM2 llmStage;
  class RepeatLLM1,RepeatLLM2,AlignEvent,Event,Frame,AgentRole,PatientRole,ThemeRole,EventList,ResolvedEvent process;
  class CasefileSchema,EventSequenceSchema,ParsedCasefile,ParsedEventSequence,ResolvedFrame,ResolvedAgent,ResolvedPatient,ResolvedTheme data;
  class Suspects,Victims,Weapons,Tools resource;
  class CaseFileCompletenessCheck,EventSequenceCompletenessCheck decision;
```