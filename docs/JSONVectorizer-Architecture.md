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
      Init --> StorePeriod["self.period = period"]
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

    NormalizeValue["Normalize: linear_value / period"]
    PredictMethod --> NormalizeValue

    ComputeCos["Compute X: cos(acos(linear_value/period))"]
    ComputeSin["Compute Y: sin(asin(linear_value/period))"]

    NormalizeValue --> ComputeCos
    NormalizeValue --> ComputeSin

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