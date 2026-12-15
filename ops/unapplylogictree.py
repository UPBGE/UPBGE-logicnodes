from .operator import operator
from ..utilities import success
from ..utilities import strip_tree_name
from ..utilities import py_module_name_for_stripped_tree_name
from ..utilities import make_valid_name
from ..utilities import remove_tree_item_from_object
from ..utilities import remove_network_initial_status_key
from bpy.types import Operator
import bpy
import sys


@operator
class LOGIC_NODES_OT_unapply_logic_tree(Operator):
    bl_idname = "logic_nodes.unapply_logic_tree"
    bl_label = "Remove"
    bl_options = {'REGISTER', 'UNDO'}
    bl_description = "Remove the tree from the selected objects"
    tree_name: bpy.props.StringProperty(options={"SKIP_SAVE"})
    from_obj_name: bpy.props.StringProperty(options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return True

    def execute(self, context):
        tree_name = make_valid_name(self.tree_name)
        if not self.tree_name or not tree_name:
            return {"CANCELLED"}
        stripped_tree_name = strip_tree_name(self.tree_name)
        py_module_name = py_module_name_for_stripped_tree_name(
            stripped_tree_name
        )
        py_module_name = py_module_name.split('NL')[-1]
        orig_ob = getattr(bpy.context, "object", None)
        if self.from_obj_name:
            ob = next(
                (
                    o
                    for o in bpy.data.objects
                    if o.name == self.from_obj_name and o.library is None
                ),
                None,
            )
        else:
            ob = orig_ob

        if not ob or ob.library is not None:
            return {"CANCELLED"}

        def _in_view_layer(vl, target):
            if vl is None:
                return False
            return vl.objects.get(target.name) == target or (
                target.name in vl.objects
                and any(o == target for o in vl.objects)
            )

        target_sc = None
        target_vl = None
        cur_sc = getattr(bpy.context, "scene", None)
        cur_vl = getattr(bpy.context, "view_layer", None)
        if cur_sc is not None and _in_view_layer(cur_vl, ob):
            target_sc = cur_sc
            target_vl = cur_vl
        else:
            for sc in bpy.data.scenes:
                for vl in sc.view_layers:
                    if _in_view_layer(vl, ob):
                        target_sc = sc
                        target_vl = vl
                        break
                if target_vl is not None:
                    break

        module = f"nl_{tree_name.lower()}"
        gs = ob.game

        override = {"object": ob, "active_object": ob}
        prev_active = None
        active_switched = False
        had_matching_comp = any(c.module == module for c in gs.components)
        removed_all_matching = True
        try:
            if target_sc is not None and target_vl is not None:
                override["scene"] = target_sc
                override["view_layer"] = target_vl
                prev_active = target_vl.objects.active
                try:
                    target_vl.objects.active = ob
                    active_switched = True
                except RuntimeError:
                    override.pop("scene", None)
                    override.pop("view_layer", None)
            with bpy.context.temp_override(**override):
                for idx in range(len(gs.components) - 1, -1, -1):
                    if gs.components[idx].module == module:
                        if bpy.ops.logic.python_component_remove.poll():
                            res = bpy.ops.logic.python_component_remove(
                                index=idx
                            )
                            if res != {"FINISHED"}:
                                removed_all_matching = False
                        else:
                            removed_all_matching = False

                still_referenced = any(
                    c.module == module
                    for o in bpy.data.objects
                    if o.library is None
                    for c in o.game.components
                )
                if not still_referenced:
                    sys.modules.pop(module, None)
                    for text in list(bpy.data.texts):
                        if (
                            text.name == f"{module}.py"
                            and text.library is None
                        ):
                            bpy.data.texts.remove(text)

                # XXX: Remove this block in a future update; Legacy code
                #-------------------------------------------------------
                removed_legacy = False
                if py_module_name:
                    controllers = [
                        c for c in gs.controllers if py_module_name in c.name
                    ]
                    actuators = [
                        a for a in gs.actuators if py_module_name in a.name
                    ]
                    sensors = [
                        s for s in gs.sensors if py_module_name in s.name
                    ]
                    for s in sensors:
                        bpy.ops.logic.sensor_remove(
                            sensor=s.name, object=ob.name
                        )
                        removed_legacy = True
                    for c in controllers:
                        bpy.ops.logic.controller_remove(
                            controller=c.name, object=ob.name
                        )
                        removed_legacy = True
                    for a in actuators:
                        bpy.ops.logic.actuator_remove(
                            actuator=a.name, object=ob.name
                        )
                        removed_legacy = True
                # XXX: Finish
                #-------------------------------------------------------

                had_tree_item = any(
                    item.tree_name == self.tree_name
                    for item in ob.logic_trees
                )
                had_status_prop = f"NL__{tree_name}" in ob.game.properties
                if not had_matching_comp or removed_all_matching:
                    if had_tree_item:
                        remove_tree_item_from_object(ob, self.tree_name)
                    if (
                        had_status_prop
                        and bpy.ops.object.game_property_remove.poll()
                    ):
                        remove_network_initial_status_key(ob, self.tree_name)
                    if (
                        had_matching_comp
                        or had_tree_item
                        or had_status_prop
                        or removed_legacy
                    ):
                        success(
                            f"Successfully removed tree {self.tree_name} "
                            f"from object {ob.name}."
                        )
        finally:
            if active_switched and target_vl is not None:
                target_vl.objects.active = prev_active
        return {"FINISHED"}

    def remove_tree_from_object_pcoll(self, ob, treename):
        index = None
        i = 0
        for item in ob.logic_trees:
            if item.tree_name == treename:
                index = i
                break
            i += 1
        if index is not None:
            ob.logic_trees.remove(index)