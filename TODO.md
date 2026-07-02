1. Fix catamorphism behavior for NestedStructureFlattener
    - substructures must be flattened or folded/aggregated correctly
    - aggregate statistical features must be created
    - pandas Series for categorical and quantitative variables should be assigned the correct dtype instead of just 'object'
2. Update documentation for new pipeline architecture
3. Use Streamlit, V0 or something to build simple frontend.