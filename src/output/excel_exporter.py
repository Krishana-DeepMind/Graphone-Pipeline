"""
excel_exporter.py — Exports pipeline data to a local Excel file with multiple tabs.
"""
import os
import pandas as pd
from typing import Dict, List, Any
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from src.config import Config
from src.logger import get_logger

logger = get_logger("excel_exporter")

class ExcelExporter:
    """Exports pipeline data to a local Excel file."""

    def __init__(self, filename="graphone_data.xlsx"):
        self.filepath = os.path.join(Config.OUTPUT_DIR, filename)

    def _flatten_dict(self, d: Dict, parent_key: str = "", sep: str = "_") -> Dict:
        """Flattens a nested dictionary."""
        items = []
        for k, v in d.items():
            new_key = f"{parent_key}{sep}{k}" if parent_key else k
            if isinstance(v, dict):
                items.extend(self._flatten_dict(v, new_key, sep=sep).items())
            else:
                items.append((new_key, v))
        return dict(items)

    def export_all(self, all_data: Dict[str, List[Dict[str, Any]]]):
        """
        Export all datasets to a multi-tab Excel file.
        
        Args:
            all_data: Dictionary mapping tab names to lists of dictionaries.
        """
        logger.info("starting_excel_export", filepath=self.filepath)
        
        # Mapping of data keys to Excel sheet names
        sheet_mapping = {
            "startups": "Startups",
            "products": "Products",
            "papers": "Research Papers",
            "jobs": "Jobs",
            "news": "News",
            "entity_mapping": "Entity Mapping Log"
        }
        
        try:
            with pd.ExcelWriter(self.filepath, engine="openpyxl") as writer:
                for key, data_list in all_data.items():
                    sheet_name = sheet_mapping.get(key, key)
                    
                    if not data_list:
                        # Create an empty dataframe with a single column if no data
                        df = pd.DataFrame([{"Message": "No data available"}])
                    else:
                        # Flatten the nested dictionaries
                        flattened_data = [self._flatten_dict(item) for item in data_list]
                        df = pd.DataFrame(flattened_data)
                    
                    # Write to Excel
                    df.to_excel(writer, sheet_name=sheet_name, index=False)
                    logger.info("exported_tab", sheet_name=sheet_name, rows=len(data_list))
            
            # Post-process for styling (auto-adjust column widths, freeze pane)
            self._apply_styling()
            
            logger.info("excel_export_success", filepath=self.filepath)
            
        except Exception as e:
            logger.error("excel_export_failed", error=str(e))
            raise

    def _apply_styling(self):
        """Apply basic styling: freeze top row, adjust column widths."""
        try:
            wb = load_workbook(self.filepath)
            for sheet in wb.sheetnames:
                ws = wb[sheet]
                
                # Freeze top row
                ws.freeze_panes = 'A2'
                
                # Auto-adjust column widths
                for col in ws.columns:
                    max_length = 0
                    column = col[0].column_letter
                    for cell in col:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    # Cap width at 50 to avoid overly wide columns
                    adjusted_width = min(max_length + 2, 50)
                    ws.column_dimensions[column].width = adjusted_width
            
            wb.save(self.filepath)
        except Exception as e:
            logger.warning("styling_failed", error=str(e))
