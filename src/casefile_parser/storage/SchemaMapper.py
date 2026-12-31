"""
SchemaMapper: converts case files between the JSON schema (CaseFileParsed)
and a CSV edge-list format.

json_schema_to_csv() turns each case's victims, suspects and stolen objects
into entities and writes one edge for every pair of them. csv_to_json_schema()
goes the other way on a best-effort basis: the conversion loses information,
and it guesses which entities are people and splits them into victims and
suspects arbitrarily.
"""
from typing import List, Dict, Union
import logging

import pandas as pd

from ..parsing_schemas.json_parser import CaseFileParsed

class SchemaMapper:
    def __init__(self,
            in_file_ext: str = "json",
            out_file_ext: str = "csv",
        ):
        self.in_file_ext = in_file_ext
        self.out_file_ext = out_file_ext

        self.logger = logging.getLogger(__name__)
    
    
    def csv_to_json_schema(self, csv_df: pd.DataFrame) -> List[Dict]:
        """
        Convert CSV edge list format to JSON schema format (best effort).
        
        Note: This is a lossy conversion as CSV edge lists contain limited metadata.
        
        Args:
            csv_df: DataFrame in CSV edge list format with 'filename' column
            
        Returns:
            List of dictionaries in CaseFileParsed schema format
        """
        if 'filename' not in csv_df.columns:
            raise ValueError("DataFrame must have 'filename' column")
            
        converted_files = []
        
        for filename, group in csv_df.groupby('filename'):
            # Create basic CaseFileParsed structure from CSV edge data
            casefile_data = {
                "filename": filename,
                "incident_case_id": filename,  # Use filename as case ID
                "primary_offense_type": "",  # Unknown from CSV
                "additional_notes": f"Converted from CSV edge list with {len(group)} relationships"
            }
            
            # Try to infer some information from edge list structure
            if 'source' in group.columns and 'target' in group.columns:
                # Extract unique entities as potential agents
                entities = set(group['source'].dropna().tolist() + group['target'].dropna().tolist())
                
                # Simple heuristic: entities with person-like names become suspects/victims
                person_entities = [e for e in entities if isinstance(e, str) and ' ' in e and len(e.split()) <= 3]
                
                if person_entities:
                    # Arbitrarily assign first half as victims, second half as suspects
                    mid_point = len(person_entities) // 2
                    casefile_data["victims_and_targets"] = person_entities[:mid_point] if mid_point > 0 else []
                    casefile_data["suspects_and_aggressors"] = person_entities[mid_point:]
            
            converted_files.append(casefile_data)
        
        self.logger.info(f"Converted {len(converted_files)} CSV files to JSON schema format")
        return converted_files
    

    def json_schema_to_csv(self, casefiles: List[Union[Dict, CaseFileParsed]]) -> pd.DataFrame:
        """
        Convert JSON schema format to CSV edge list format.

        Args:
            casefiles: List of CaseFileParsed objects or dictionaries

        Returns:
            DataFrame in CSV edge list format
        """
        edge_data = []
        
        for casefile in casefiles:
            # Handle both dict and Pydantic model formats
            if isinstance(casefile, dict):
                data = casefile
            elif hasattr(casefile, 'model_dump'):
                data = casefile.model_dump()
            else:
                self.logger.warning(f"Unknown casefile type: {type(casefile)}")
                continue
                
            filename = data.get('filename', 'unknown')
            
            # Extract entities and create edges
            entities = []
            
            # Add victims as entities
            victims = data.get('victims_and_targets', [])
            if victims:
                for victim in victims:
                    if isinstance(victim, dict):
                        entities.append(('victim', victim.get('name', str(victim))))
                    else:
                        entities.append(('victim', str(victim)))
            
            # Add suspects as entities  
            suspects = data.get('suspects_and_aggressors', [])
            if suspects:
                for suspect in suspects:
                    if isinstance(suspect, dict):
                        entities.append(('suspect', suspect.get('name', str(suspect))))
                    else:
                        entities.append(('suspect', str(suspect)))
            
            # Add objects as entities
            stolen_objects = data.get('harm_objects_stolen', [])
            if stolen_objects:
                for obj in stolen_objects:
                    if isinstance(obj, dict):
                        entities.append(('stolen_object', obj.get('name', str(obj))))
                    else:
                        entities.append(('stolen_object', str(obj)))
            
            # Create edges between entities
            case_id = data.get('incident_case_id', filename)
            offense_type = data.get('primary_offense_type', 'unknown')
            
            for i, (role1, entity1) in enumerate(entities):
                for j, (role2, entity2) in enumerate(entities[i+1:], i+1):
                    edge_data.append({
                        'filename': filename,
                        'source': entity1,
                        'target': entity2,
                        'relation': f"{role1}_to_{role2}",
                        'case_id': case_id,
                        'offense_type': offense_type
                    })
            
            # If no entities found, create a minimal edge
            if not entities:
                edge_data.append({
                    'filename': filename,
                    'source': case_id,
                    'target': offense_type,
                    'relation': 'involves',
                    'case_id': case_id,
                    'offense_type': offense_type
                })
        
        df = pd.DataFrame(edge_data)
        self.logger.info(f"Converted {len(casefiles)} JSON files to CSV edge list format")
        return df