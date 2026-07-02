# Schema-Oriented Vectorization Pipeline

## Serialization to vector schema mapping
Due to the scale and variety of the casefile fields being parsed and processed, a Pydantic schema-centered framework is used.
The various Mapper classes offer a rudimentary but scalable means of mapping the parsed casefiles' ontology to that of the vectorized files' fields.

```mermaid
graph LR

%% =====================================================
%% Parsed Layer (grouped by parsing_schemas modules)
%% =====================================================
subgraph Parsed

    subgraph EntityParsedModule["EntityParsed"]
        EntityParsed
    end

    subgraph MotiveParsedModule["MotiveParsed"]
        MotiveParsed
    end

    subgraph ObjectParsedModule["ObjectParsed"]
        ObjectParsed
        WeaponToolParsed
        ClothingParsed
        DamagedObjectParsed
        StolenObjectParsed
    end

    subgraph DrugParsedModule["DrugParsed"]
        DrugParsed
    end

    subgraph AgentsParsedModule["AgentsParsed"]
        PersonParsed
        GroupOfPeopleParsed
        OrganizationParsed
    end

    subgraph EventParsedModule["EventParsed"]
        EventWithReferentIDsParsed
        PlanningEventParsed
        AttackEventParsed
        ComplexEventParsed
    end

    subgraph CaseFileParsedModule["CaseFileParsed"]
        CaseFileParsed
    end

    subgraph EventSequenceParsedModule["EventSequenceParsed"]
        EventSequenceParsed
    end
end

%% =====================================================
%% Mapper Layer (grouped by mapper modules)
%% =====================================================
subgraph Mapper

    subgraph MotiveMapperModule["MotiveMapper"]
        MotiveMapper
    end

    subgraph ObjectMapperModule["ObjectMapper"]
        ObjectMapper
        WeaponToolMapper
        ClothingMapper
        DamagedObjectMapper
        StolenObjectMapper
    end

    subgraph DrugMapperModule["DrugMapper"]
        DrugMapper
    end

    subgraph AgentsMapperModule["AgentsMapper"]
        PersonMapper
        GroupOfPeopleMapper
        OrganizationMapper
    end

    subgraph EventMapperModule["EventMapper"]
        EventMapper
    end

    subgraph CaseFileMapperModule["CaseFileMapper"]
        CaseFileMapper
    end

    subgraph EventSequenceMapperModule["EventSequenceMapper"]
        EventSequenceMapper
    end
end

%% =====================================================
%% Vectorized Layer (grouped by vectorization_schemas modules)
%% =====================================================
subgraph Vectorized

    subgraph EntityVectorizedModule["EntityVectorized"]
        EntityVectorized
    end

    subgraph MotiveVectorizedModule["MotiveVectorized"]
        MotiveVectorized
    end

    subgraph ObjectVectorizedModule["ObjectVectorized"]
        ObjectVectorized
        DamagedObjectVectorized
        ValuedObjectVectorized
    end

    subgraph DrugVectorizedModule["DrugVectorized"]
        DrugVectorized
    end

    subgraph AgentsVectorizedModule["AgentsVectorized"]
        PersonVectorized
        GroupOfPeopleVectorized
    end

    subgraph EventVectorizedModule["EventVectorized"]
        EventVectorized
    end

    subgraph CaseFileVectorizedModule["CaseFileVectorized"]
        CaseFileVectorized
    end

    subgraph EventSequenceVectorizedModule["EventSequenceVectorized"]
        EventSequenceVectorized
    end
end

%% =====================================================
%% Parsed → Mapper
%% =====================================================
MotiveParsed --> MotiveMapper

ObjectParsed --> ObjectMapper
WeaponToolParsed --> WeaponToolMapper
ClothingParsed --> ClothingMapper
DamagedObjectParsed --> DamagedObjectMapper
StolenObjectParsed --> StolenObjectMapper

DrugParsed --> DrugMapper

PersonParsed --> PersonMapper
GroupOfPeopleParsed --> GroupOfPeopleMapper
OrganizationParsed --> OrganizationMapper

EventWithReferentIDsParsed --> EventMapper
PlanningEventParsed --> EventMapper
AttackEventParsed --> EventMapper
ComplexEventParsed --> EventMapper

CaseFileParsed --> CaseFileMapper
EventSequenceParsed --> EventSequenceMapper

%% =====================================================
%% Mapper → Vectorized (collapsed targets)
%% =====================================================
MotiveMapper --> MotiveVectorized

ObjectMapper --> ObjectVectorized
WeaponToolMapper --> ObjectVectorized
ClothingMapper --> ObjectVectorized

DamagedObjectMapper --> DamagedObjectVectorized
StolenObjectMapper --> ValuedObjectVectorized

DrugMapper --> DrugVectorized

PersonMapper --> PersonVectorized
GroupOfPeopleMapper --> GroupOfPeopleVectorized
OrganizationMapper --> EntityVectorized

EventMapper --> EventVectorized

CaseFileMapper --> CaseFileVectorized
EventSequenceMapper --> EventSequenceVectorized
```

## Vector schema denester
Feed a `CaseFileVectorized` schema instance to the `NestedStructureFlattener`.
`NestedStructureFlattener` concatenates non-schema objects/fields to a Pandas series and passes lists of Pydantic schema instances to an `apply_catamorphism` method.
`apply_catamorphism` flattens each schema instance provided to it and then creates additional fields for the flattened substructures' fields' summary statistics, namely:
### For integer and float types:
- mean
- skewedness
- standard deviation
- maximum
- minimum
- number of instances with non-nan values for the current field
### For boolean types:
- (number of "True"s)/(number of "True"s + number of "False"s)
- number of instances with non-nan values for the current field
### For numpy.ndarray types (vectors):
- mean
- number of instances with non-nan values for the current field

During this flattening process, `apply_catamorphism` should also create a "count" field to indicate the number of schema instances that were folded.

```mermaid
flowchart TD

    subgraph NestedStructureFlattener
        __call__
        C[Concatenate non-schema fields to Pandas Series]
        D[Extract lists of Pydantic schema instances]
        subgraph apply_catamorphism
            F[Flatten each schema instance]
            G[Aggregate fields across instances]
            H[Create count field for the number of folded schemas]
        end
    end
    

    subgraph STATS[Field-Level Statistics]
        subgraph SERIES[pandas Series]
            apply_series[treat each row of the series as a separate field]
        end

        subgraph NUM[Int / Float]
            mean
            skew
            standard_deviation
            min
            max
            I1[non-NaN count]
        end

        subgraph BOOL[Boolean]
            J1[True ratio]
            J2[non-NaN count]
        end

        subgraph VEC[numpy ndarray]
            K1[mean]
            K2[non-NaN count]
        end
    end
    
    Compose[Concatenate schema statistic fields with non-schema fields]

    CaseFileVectorized --> __call__
    __call__ --> C
    __call__ --> D

    D --> F
    D --> G
    D --> H

    F --> __call__

    G --> SERIES
    G --> NUM
    G --> BOOL
    G --> VEC

    SERIES --> NUM
    SERIES --> BOOL
    SERIES --> VEC

    C --> Compose
    STATS --> Compose
```