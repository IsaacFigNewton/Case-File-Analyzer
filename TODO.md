1. Fix catamorphism behavior for NestedStructureFlattener
    - substructures must be flattened or folded/aggregated correctly
    - aggregate statistical features must be created
    - pandas Series for categorical and quantitative variables should be assigned the correct dtype instead of just 'object'
2. Update documentation for new pipeline architecture
3. Refactor the contents of the notebooks under lambdas/* and examples/json_parser/* into a single AWS lambda that performs parsing and vectorization, storing the json of the parsed case files in one DynamoDB table and the vectorized case files in another
    - summary stats should be returned via logger in JSON format
    - refactor the notebook visualizations into dedicated JS files within frontend/*
4. Create a static frontend that is run via Vite. This frontend should be deployed to a dedicated S3 bucket and have the API gateway URL updated once the lambdas and their routes have been deployed. This frontend takes a user-uploaded case file, calls an API Gateway route for parsing/vectorization of the uploaded file
5. Add another lambda for retrieving a single serialized case file entry from the associated DynamoDB table
6. Add another lambda for retrieving all case file embeddings that match a filter
7. Write a dedicated JS file for frontend/analytics.html that calls the API Gateway route associated with loading all case file embeddings that match a filter