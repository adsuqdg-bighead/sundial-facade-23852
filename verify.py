"""Sundial 1.0.0  |  Run in a disposable Blender process as described in README.md.
Measure final evaluated geometry, without importing the construction script.
"""
import bpy
import numpy as np

def require(ok,message):
    if not ok:
        raise RuntimeError(message)

def numbers(data,key,width,dtype=np.float32):
    values=np.empty(len(data)*width,dtype=dtype)
    data.foreach_get(key,values)
    return values.reshape((-1,width)) if width>1 else values

def close(actual,expected,label,tol=.0001):
    require(np.allclose(actual,expected,atol=tol,rtol=0),label)

wall=bpy.data.objects['日晷 | Sundial']
mod=wall.modifiers[0]
inputs=mod.node_group.interface.items_tree
keys=('Bays','Floors','Angle (deg)','Split zones','Left (deg)')
params=[getattr(mod.properties.inputs,inputs[k].identifier) for k in keys]
initial=tuple(p.value for p in params)
require(initial==(6,4,28.,False,-48.),'Use the original, unmodified base file')
require(wall.modifiers[1].type=='BEVEL' and wall.modifiers[1].show_viewport,'Missing bevel')
require(not list(bpy.utils.blend_paths()) and not bpy.data.libraries,'External path or library')
require(not any(n.type=='UNDEFINED' for tree in bpy.data.node_groups for n in tree.nodes),'Unknown node type')
require(not any(i.source=='FILE' for i in bpy.data.images),'Unexpected file image')
print('PASS Blender',bpy.app.version_string,'| embedded resources | no external paths')
def inspect_case(b,f,angle,split=False,left=-48.):
    for p,v in zip(params,(b,f,float(angle),split,float(left))):
        p.value=v
    wall.update_tag()
    bpy.context.view_layer.update()
    evaluated=wall.evaluated_get(bpy.context.evaluated_depsgraph_get())
    require(not list(mod.node_warnings),'Geometry nodes warning')
    mesh=evaluated.to_mesh()
    try:
        xyz=numbers(mesh.vertices,'co',3)
        require(np.isfinite(xyz).all(),'Non-finite coordinates')
        close(xyz.min(0)[[0,2]],[0,0],'Lower left corner')
        close(xyz.max(0)[[0,2]],[3.6*b,3*f+.26],'Width or coping height')
        parts=numbers(mesh.attributes['sd_part'].data,'value',1,np.int32)
        require(set(np.unique(parts))=={10,20,30,31,40,50},'Missing facade component')
        polys=mesh.polygons
        centers=numbers(polys,'center',3)
        normals=numbers(polys,'normal',3)
        areas=numbers(polys,'area',1)
        # Broad faces of the ceramic core survive the bevel. Pair them by floor and X.
        mask=(parts==30)&(areas>.8)
        def side(sign):
            q=mask&(normals[:,0]*sign>0)
            c=centers[q];n=normals[q]
            require(len(c)==7*b*f,'Wrong number of broad faces')
            order=np.lexsort((c[:,0],np.floor(c[:,2]/3)))
            return c[order],n[order]
        pc,pn=side(1)
        mc,mn=side(-1)
        expected=np.array([(i*3.6+j*.45,-.424,k*3+1.52) for k in range(f) for i in range(b) for j in range(1,8)])
        close((pc+mc)*.5,expected,'Pivot grid')
        close(pn,-mn,'Opposite faces')
        close(pc-mc,pn*.068,'Blade thickness')
        degrees=np.degrees(np.arctan2(pn[:,1],pn[:,0]))
        target=np.where((expected[:,0]<3.6*((b+1)//2))&split,left,angle)
        close(degrees,target,'Signed blade rotation',.003)
        close(pn[:,2],0,'Blade is not vertical')
        # Check every jamb, including both ends and every added floor.
        jamb=centers[(parts==10)&(normals[:,1]<-.9999)&(areas>.27)&(areas<.36)]
        expected_jambs=np.array([(i*3.6+x,-.547,k*3+1.6075) for k in range(f) for i in range(b) for x in (.057,3.543)])
        require(len(jamb)==len(expected_jambs),'Missing jamb')
        close(jamb[np.lexsort((jamb[:,0],np.floor(jamb[:,2]/3)))],expected_jambs,'Jamb placement')
        # A cylinder centred on each real pivot bounds its entire rotating assembly.
        loop_vertices=numbers(mesh.loops,'vertex_index',1,np.int32)
        starts=numbers(polys,'loop_start',1,np.int32)
        sizes=np.diff(np.append(starts,len(loop_vertices)))
        rot=np.repeat((parts==30)|(parts==31),sizes)
        moving=xyz[loop_vertices[rot]]
        x=moving[:,0]
        near=np.round(x/.45)*.45
        radius=np.hypot(x-near,moving[:,1]+.424).max()
        require(radius<.203,'Blade reaches outside its clearance envelope')
        require(.45-2*radius>.044 and .424-radius>.15,'Insufficient clearance')
        print(f'PASS {b:02}x{f:02} | fins {len(pc):4} | {b*3.6:.2f} x {3*f+.26:.2f} m | left {target[0]:g} right {target[-1]:g} deg | radius {radius:.5f} m')
        if b==6 and f==4:
            fixed=np.isin(parts,[10,20,40,50])
            right=(~fixed)&(centers[:,0]>10.8)
            return xyz,centers[fixed],centers[right]
    finally:
        evaluated.to_mesh_clear()

try:
    base=inspect_case(6,4,28)
    inspect_case(6,5,28)
    inspect_case(4,5,28)
    inspect_case(4,5,0)
    zones=inspect_case(6,4,28,True,-48.)
    close(zones[1],base[1],'Frame, pivots or roof moved')
    close(zones[2],base[2],'Right zone changed')
    require(not np.array_equal(zones[0],base[0]),'Left zone did not move')
    print('PASS independent left zone, right zone and fixed assembly unchanged')
    inspect_case(5,3,45,True,-30.)
    inspect_case(1,1,-75)
    inspect_case(16,10,75,True,-75.)
    reset=inspect_case(*initial)
    close(reset[0],base[0],'Reset failed')
    print('PASS reset, all evaluated vertex coordinates within 0.1 mm')
    print('PASS Sundial 1.0.0 | 9 evaluations')
finally:
    for p,v in zip(params,initial):
        p.value=v
    wall.update_tag()
    bpy.context.view_layer.update()
