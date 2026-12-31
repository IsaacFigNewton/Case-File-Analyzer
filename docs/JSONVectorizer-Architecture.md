# Vectorization Control Flow Diagrams


## CyclicVectorizer
```mermaid
flowchart TD
  %% Layout direction
  %% Sections: Inputs | CyclicVectorizer Class | Processing | Output

  %% --------------------
  %% Data & Model Inputs
  %% --------------------
  subgraph Inputs["Data & Model Inputs"]
    direction TB
    Period["period: float"]
    LinearValue["linear_value: float"]
    TrainingData["Training Data: X, y"]
  end

  %% --------------------
  %% CyclicVectorizer Class
  %% --------------------
  subgraph CyclicVectorizerClass["CyclicVectorizer (implements IVectorizer)"]
    direction TB

    subgraph Initialization["Initialization"]
      direction TB
      Init["__init__(period)"]
      Period --> Init
      Init --> CheckPeriod{"period > 0?"}
      CheckPeriod -- No --> RaisePeriod["raise ValueError"]
      CheckPeriod -- Yes --> StorePeriod["self.period = period"]
    end

    subgraph Methods["Methods"]
      direction TB
      FitMethod["fit(X, y)"]
      PredictMethod["predict(linear_value)"]

      TrainingData --> FitMethod
      FitMethod --> ReturnSelf["return self (no training performed)"]

      LinearValue --> PredictMethod
      StorePeriod --> PredictMethod
    end
  end

  %% --------------------
  %% Processing Pipeline
  %% --------------------
  subgraph Processing["Cyclic Transformation"]
    direction TB

    ComputeAngle["Angle: 2π · linear_value / period"]
    PredictMethod --> ComputeAngle

    ComputeCos["Compute X: cos(angle)"]
    ComputeSin["Compute Y: sin(angle)"]

    ComputeAngle --> ComputeCos
    ComputeAngle --> ComputeSin

    CreateSeries["Create pd.Series with angular_x and angular_y"]
    ComputeCos --> |angular_x| CreateSeries
    ComputeSin --> |angular_y| CreateSeries
  end

  %% --------------------
  %% Output
  %% --------------------
  subgraph Output["Output"]
    direction TB
    CreateSeries --> ResultSeries["pd.Series({'angular_x': cos_value, 'angular_y': sin_value})"]
  end

  %% --------------------
  %% Data Flow Connections
  %% --------------------
  Initialization --> Methods
```

Values one period apart map to the same point, and values half a period apart map to opposite points.


## SpiralVectorizer
Encodes a date or time, split into components, as a point on a spiral. `linear_t` keeps values from different cycles apart; the angle shows where the value falls within one cycle.

`CaseFileMapper` builds one vectorizer for dates and one for times from the `spiral_encodings` section of `src/casefile_parser/config/vectorization_config.json`:

| Encoding | Components (in order) | Weights | `linear_t` unit | `cycle_length` (one turn) |
|---|---|---|---|---|
| `date` | month, day, year | 30.44, 1, 365.25 | days | 365.25 (one year) |
| `time` | hour, minute | 60, 1 | minutes | 1440 (one day) |

`TemporalProcessor` parses the date and time strings with the `formats` listed in the same section (`%Y-%m-%d` for dates; `%H:%M` and `%H:%M:%S` for times) and returns the components in the order shown. The same date in two different years has the same angle, and noon is opposite midnight.

```mermaid
flowchart TD
  %% Sections: Config | SpiralVectorizer Class | Processing | Output

  %% --------------------
  %% Config & Inputs
  %% --------------------
  subgraph Inputs["Config & Inputs"]
    direction TB
    Config("vectorization_config.json: spiral_encodings")
    Config --> Weights["periods: weight of each component"]
    Config --> Cycle["cycle_length: linear_t per full turn"]
    Config --> Formats["formats, components"]
    RawValue["date or time string"]
    RawValue --> Parse["TemporalProcessor.parse_components"]
    Formats --> Parse
    Parse --> Values["values: list of components, or None"]
  end

  %% --------------------
  %% SpiralVectorizer Class
  %% --------------------
  subgraph SpiralVectorizerClass["SpiralVectorizer (implements IVectorizer)"]
    direction TB
    Init["__init__(periods, cycle_length=2π)"]
    Weights --> Init
    Cycle --> Init
    Init --> CheckCycle{"cycle_length > 0?"}
    CheckCycle -- No --> RaiseCycle["raise ValueError"]
    CheckCycle -- Yes --> PredictMethod["predict(values)"]
    Values --> PredictMethod
  end

  %% --------------------
  %% Processing
  %% --------------------
  subgraph Processing["Spiral Transformation"]
    direction TB
    IsNone{"values is None?"}
    PredictMethod --> IsNone
    IsNone -- Yes --> NoneSeries["Series of Nones"]
    IsNone -- No --> CheckLen{"len(values) == len(periods)?"}
    CheckLen -- No --> RaiseLen["raise ValueError"]
    CheckLen -- Yes --> Linear["linear_t = Σ values[i] · periods[i]"]
    Linear --> Angle["angle = 2π · linear_t / cycle_length"]
    Angle --> ComputeCos["angular_x = cos(angle)"]
    Angle --> ComputeSin["angular_y = sin(angle)"]
  end

  %% --------------------
  %% Output
  %% --------------------
  subgraph Output["Output"]
    direction TB
    ResultSeries["pd.Series({'components', 'linear_t', 'angular_x', 'angular_y'})"]
    Linear --> ResultSeries
    ComputeCos --> ResultSeries
    ComputeSin --> ResultSeries
    NoneSeries --> ResultSeries
  end
```

Missing start or end values are filled later in the pipeline: `DataImputer.impute_temporal_bidirectional` copies `linear_t`, `angular_x` and `angular_y` between the start and end fields listed in the config's `temporal_field_pairs` (`dates_start`/`dates_end` and `times_start`/`times_end`).


## TaxonomicVectorizer
```mermaid
flowchart TD
  %% Layout direction
  %% Sections: Inputs | Taxonomy Manager | Vectorizer & Encoder | Modeling | Alignment & Output

  %% --------------------
  %% Data & Model Inputs
  %% --------------------
  subgraph Inputs["Data & Models"]
    direction TB
    TaxonomyCSV("taxonomy.csv")
    TaxonomyCSV --> TaxonomyDF["taxonomy DataFrame"]
    EmbeddingModel[EmbeddingModel]
    DirtyStr["string to classify"]
    DirtyStr --> Embed["embed(text)"]
    EmbeddingModel --> Embed
    Embed --> DirtyStrVect["text vector"]
  end

  %% --------------------
  %% Model subgraph
  %% --------------------
  subgraph Model["Model"]
    direction TB

    subgraph Classes["Classes"]
        direction TB
        TM[TaxonomyManager]
        TV[TaxonomicVectorizer]
    end

    TM --> |get_features| TaxonomyDFFeatures
    TM --> |get_vectors| TaxonomyDFVectors
    TaxonomyDF --> TaxonomyDFFeatures["features (rows = paths)"]
    TaxonomyDF --> TaxonomyDFVectors["leaf vectors (rows = leaves)"]
    
    MOHE[MultiOneHotEncoder]
    TaxonomyDFFeatures --> GetAllDummies["pd.get_dummies per feature"]
    OneHotDF["one-hot-encoded taxonomy features"]
    MOHE --> GetAllDummies --> OneHotDF
    TV -->|fit| TV_fit["fit(): build KNN on leaf vectors"]
    TV -->|predict| TV_predict["predict(): nearest leaf index"]
    TV -->|align| TV_align["align(): map index to a one-hot encoded dataframe row"]
    TaxonomyDFVectors --> TV_fit
    TV_fit --> KNNModel["KNN model"]
    KNNModel --> TV_predict
    DirtyStrVect --> TV_predict
    TV_predict --> BestClass["best taxonomy row index"]
  end

  %% --------------------
  %% Output
  %% --------------------
  subgraph AlignOut["Output"]
    direction TB
    OneHotDF --> TV_align
    BestClass --> TV_align
    TV_align --> AlignedTaxonomyPath["Aligned taxonomy path (pandas.Series)"]
  end
```

## MultiTaxonomicVectorizer
Run TaxonomicVectorizer on each string in a set of "dirty strings" to classify, then return the sum of their one-hot vectors along axis 1 (columns).
```mermaid

```