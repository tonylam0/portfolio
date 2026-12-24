#!/bin/bash
set -e
mkdir -p "$1/ph"; cd "$1/ph"
get() { [ -s "$1" ] || curl -sfL -A desk-scene/1.0 -o "$1" "$2"; }
for t in white_oak_veneer painted_plaster_wall rough_linen bamboo_veneer; do
  for m in diff rough; do get "${t}_$m.jpg" "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/$t/${t}_${m}_2k.jpg" & done
done
p=potted_plant_02
mkdir -p $p/textures anthurium_botany_01/textures
get $p/$p.gltf "https://dl.polyhaven.org/file/ph-assets/Models/gltf/1k/$p/${p}_1k.gltf" &
get $p/$p.bin "https://dl.polyhaven.org/file/ph-assets/Models/gltf/8k/$p/$p.bin" &
for m in pot_diff pot_rough pot_nor_gl leaves_diff leaves_rough leaves_nor_gl; do get "$p/textures/${p}_${m}_1k.jpg" "https://dl.polyhaven.org/file/ph-assets/Models/jpg/1k/$p/${p}_${m}_1k.jpg" & done
p=anthurium_botany_01
for m in diff nor_gl; do get "$p/textures/${p}_${m}_1k.jpg" "https://dl.polyhaven.org/file/ph-assets/Models/jpg/1k/$p/${p}_${m}_1k.jpg" & done
for m in diff rough disp; do get "wood_table_001_$m.jpg" "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/4k/wood_table_001/wood_table_001_${m}_4k.jpg" & done
get NothingYouCouldDo.ttf "https://github.com/google/fonts/raw/main/ofl/nothingyoucoulddo/NothingYouCouldDo.ttf" &
wait
