#!/bin/bash
source ../../venv/bin/activate
for i in 20 70 120 170 220 270 320 370 420 470; do
    end=$((i + 49))
    echo "Processing pages $i to $end..."
    python3 pipeline/ocr/ocr_split_pages_refined.py         --pdf sources/pdfs/Mabille_Adolphe_Sesuto_English_Dictionary.pdf         --output-dir historical/mabille/images_refined         --start-page $i --end-page $end --gutter 0.05
    
    python3 pipeline/ocr/vision_model_extractor.py         --img-dir historical/mabille/images_refined         --out-file historical/mabille/batch_$i_$end.json
done
