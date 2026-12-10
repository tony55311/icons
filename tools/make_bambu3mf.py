"""Write a Bambu Studio *project* 3MF (production-extension layout + model_settings + project_settings)
so per-part filament assignment and filament colours survive opening in Bambu Studio.

usage: make_bambu3mf.py out.3mf ObjectName part.stl:extruder:name:#RRGGBB [...]
Filament slot N gets the colour of the (first) part using extruder N.
"""
import sys, uuid, zipfile, json, trimesh

out, oname, specs = sys.argv[1], sys.argv[2], [a.split(':') for a in sys.argv[3:]]
parts = [(trimesh.load(p), int(e), n, c) for p, e, n, c in specs]
lo = [min(m.bounds[0][i] for m, *_ in parts) for i in range(3)]
hi = [max(m.bounds[1][i] for m, *_ in parts) for i in range(3)]
cx, cy, cz = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2   # object origin = bbox centre
U = lambda: str(uuid.uuid4())

def mesh_xml(m):
    v = ''.join(f'<vertex x="{x-cx:.5f}" y="{y-cy:.5f}" z="{z-cz:.5f}"/>' for x, y, z in m.vertices)
    t = ''.join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.faces)
    return f'<mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh>'

NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
      'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
      'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"')
N = len(parts); root_id = N + 1
sub = (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS}>\n'
       '<metadata name="BambuStudio:3mfVersion">1</metadata>\n<resources>\n' +
       '\n'.join(f'<object id="{i+1}" p:UUID="{U()}" type="model">{mesh_xml(m)}</object>' for i, (m, *_) in enumerate(parts)) +
       '\n</resources>\n<build/>\n</model>\n')
I = '1 0 0 0 1 0 0 0 1 0 0 0'
comps = ''.join(f'<component p:path="/3D/Objects/object_1.model" objectid="{i+1}" p:UUID="{U()}" transform="{I}"/>' for i in range(N))
item_tf = f'1 0 0 0 1 0 0 0 1 128 128 {cz:.5f}'
root = (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS}>\n'
        '<metadata name="Application">BambuStudio-01.10.02.76</metadata>\n'
        '<metadata name="BambuStudio:3mfVersion">1</metadata>\n'
        f'<metadata name="Title">{oname}</metadata>\n<resources>\n'
        f'<object id="{root_id}" p:UUID="{U()}" type="model"><components>{comps}</components></object>\n'
        f'</resources>\n<build p:UUID="{U()}"><item objectid="{root_id}" p:UUID="{U()}" transform="{item_tf}" printable="1"/></build>\n</model>\n')
rels_model = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
              '<Relationship Target="/3D/Objects/object_1.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '<Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
ctypes = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
          '<Default Extension="png" ContentType="image/png"/>\n'
          '<Default Extension="config" ContentType="text/xml"/>\n</Types>\n')
M16 = '1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1'
part_xml = ''.join(f'''
    <part id="{i+1}" subtype="normal_part">
      <metadata key="name" value="{n}"/>
      <metadata key="matrix" value="{M16}"/>
      <metadata key="source_file" value="{n}.stl"/>
      <metadata key="source_object_id" value="0"/>
      <metadata key="source_volume_id" value="{i}"/>
      <metadata key="extruder" value="{e}"/>
      <mesh_stat edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>
    </part>''' for i, (m, e, n, c) in enumerate(parts))
settings = f'''<?xml version="1.0" encoding="UTF-8"?>
<config>
  <object id="{root_id}">
    <metadata key="name" value="{oname}"/>
    <metadata key="extruder" value="1"/>{part_xml}
  </object>
  <plate>
    <metadata key="plater_id" value="1"/>
    <metadata key="plater_name" value=""/>
    <metadata key="locked" value="false"/>
    <model_instance>
      <metadata key="object_id" value="{root_id}"/>
      <metadata key="instance_id" value="0"/>
      <metadata key="identify_id" value="101"/>
    </model_instance>
  </plate>
  <assemble>
   <assemble_item object_id="{root_id}" instance_id="0" transform="{item_tf}" offset="0 0 0" />
  </assemble>
</config>
'''
nfil = max(e for _, e, _, _ in parts)
colours = ['#FFFFFF'] * nfil
for _, e, _, c in reversed(parts): colours[e - 1] = c.upper()
proj = {
    "version": "01.10.02.76",
    "printer_settings_id": "Bambu Lab X1 Carbon 0.4 nozzle",
    "print_settings_id": "0.16mm Optimal @BBL X1C",
    "layer_height": "0.16",
    "filament_colour": colours,
    "filament_type": ["PLA"] * nfil,
    "filament_settings_id": ["Bambu PLA Basic @BBL X1C"] * nfil,
    "filament_ids": ["GFA00"] * nfil,
    "filament_vendor": ["Bambu Lab"] * nfil,
}
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('[Content_Types].xml', ctypes)
    z.writestr('_rels/.rels', rels)
    z.writestr('3D/3dmodel.model', root)
    z.writestr('3D/_rels/3dmodel.model.rels', rels_model)
    z.writestr('3D/Objects/object_1.model', sub)
    z.writestr('Metadata/model_settings.config', settings)
    z.writestr('Metadata/project_settings.config', json.dumps(proj, indent=4))
print('ok', out, 'filaments', colours)
