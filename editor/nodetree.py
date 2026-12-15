from bpy.types import Context, NodeTree
from bpy.types import NodeReroute
from bpy.types import NodeInputs
from bpy.types import NodeOutputs
from bpy.types import NodeSocket
from bpy.props import StringProperty
from bpy.props import CollectionProperty
from bpy.props import BoolProperty
from bpy.props import IntProperty
from ..utilities import make_valid_name
from ..utilities import error
from ..utilities import warn
from ..utilities import success
from ..utilities import add_tree_to_active_objects
from ..props.logictreeproperty import LogicNodesLogicTreeProperty
import bpy
import sys
import keyword
from time import time

_UPDATING_NAMES = False


def is_updating_names() -> bool:
    return _UPDATING_NAMES


def _is_valid_ident(name: str) -> bool:
    return bool(name) and name.isidentifier() and not keyword.iskeyword(name)


class LogicNodeTree(NodeTree):
    bl_idname = "BGELogicTree"
    bl_label = "Logic Node Editor"
    bl_icon = "OUTLINER"
    bl_category = "Scripting"

    def group_update(self, context: Context) -> None:
        for n in self.nodes:
            n.group_update(self)

    changes_staged: BoolProperty(default=False)

    type: StringProperty(default='LOGIC')
    old_name: StringProperty()
    properties: CollectionProperty(type=LogicNodesLogicTreeProperty, name='Properties')

    @classmethod
    def poll(cls, context):
        return True

    def get_name(self):
        pass

    def update_name(self, update=True):
        global _UPDATING_NAMES
        if _UPDATING_NAMES:
            return
        _UPDATING_NAMES = True
        try:
            self._update_name_impl(update=update)
        finally:
            _UPDATING_NAMES = False

    def _update_name_impl(self, update=True):
        if self.library is not None:
            return
        clsname = make_valid_name(self.name)
        if not _is_valid_ident(clsname):
            error(
                "Tree name must produce a valid Python identifier "
                "(cannot be empty, start with a digit, or be a keyword)!"
            )
            if (
                self.old_name
                and _is_valid_ident(make_valid_name(self.old_name))
            ):
                self.name = self.old_name
                if self.name == self.old_name:
                    return
            else:
                self.name = "LogicTree"
            clsname = make_valid_name(self.name)

        tree_len_max = getattr(
            bpy.types.NodeTree.bl_rna.properties.get("name"), "length_max", 0
        )
        text_len_max = getattr(
            bpy.types.Text.bl_rna.properties.get("name"), "length_max", 0
        )
        gos_rna = bpy.types.GameObjectSettings.bl_rna
        prop_rna = gos_rna.properties.get("properties")
        prop_len_max = (
            getattr(
                prop_rna.fixed_type.bl_rna.properties.get("name"),
                "length_max",
                0,
            )
            if prop_rna and prop_rna.fixed_type
            else 0
        )
        comp_rna = gos_rna.properties.get("components")
        comp_name_len_max = (
            getattr(
                comp_rna.fixed_type.bl_rna.properties.get("name"),
                "length_max",
                0,
            )
            if comp_rna and comp_rna.fixed_type
            else 0
        )
        comp_mod_len_max = (
            getattr(
                comp_rna.fixed_type.bl_rna.properties.get("module"),
                "length_max",
                0,
            )
            if comp_rna and comp_rna.fixed_type
            else 0
        )
        try:
            comp_op_rna = bpy.ops.logic.python_component_register.get_rna_type()
            comp_op_len_max = getattr(
                comp_op_rna.properties.get("component_name"), "length_max", 0
            )
        except Exception:
            comp_op_len_max = 0
        tree_max = (tree_len_max - 1) if tree_len_max > 1 else 63
        text_max = (text_len_max - 1) if text_len_max > 1 else 63
        prop_max = (prop_len_max - 1) if prop_len_max > 1 else 63
        comp_name_max = (
            (comp_name_len_max - 1) if comp_name_len_max > 1 else 63
        )
        comp_mod_max = (
            (comp_mod_len_max - 1) if comp_mod_len_max > 1 else 63
        )
        comp_op_max = (comp_op_len_max - 1) if comp_op_len_max > 1 else None
        limits = [
            tree_max,
            max(1, text_max - 6),
            max(1, prop_max - 4),
            max(1, comp_mod_max - 3),
            max(1, comp_name_max),
        ]
        if comp_op_max is not None:
            limits.append(max(1, (comp_op_max - 4) // 2))
        max_id_bytes = min(limits)
        existing_trees = {
            make_valid_name(tree.name).lower(): tree
            for tree in bpy.data.node_groups
            if isinstance(tree, LogicNodeTree)
            and tree != self
            and tree.library is None
        }

        def _exceeds_limits(c_name: str) -> bool:
            return (
                len(f"nl_{c_name.lower()}.py".encode("utf-8")) > text_max
                or len(f"NL__{c_name}".encode("utf-8")) > prop_max
                or len(f"nl_{c_name.lower()}".encode("utf-8")) > comp_mod_max
                or len(c_name.encode("utf-8")) > comp_name_max
                or (
                    comp_op_max is not None
                    and len(f"nl_{c_name.lower()}.{c_name}".encode("utf-8"))
                    > comp_op_max
                )
            )

        needs_length_trim = _exceeds_limits(clsname)
        trimmed_cls = ""
        if needs_length_trim:
            trimmed = (
                self.name.encode("utf-8")[:max_id_bytes]
                .decode("utf-8", errors="ignore")
            )
            trimmed_cls = make_valid_name(trimmed) if trimmed else ""
            if (
                clsname
                and (
                    not trimmed_cls
                    or len(trimmed_cls) < min(len(clsname), max_id_bytes) // 2
                )
            ):
                trimmed = clsname[:max_id_bytes]
                trimmed_cls = make_valid_name(trimmed) if trimmed else ""
            if (
                trimmed
                and _is_valid_ident(trimmed_cls)
                and trimmed_cls.lower() not in existing_trees
                and trimmed not in bpy.data.node_groups
            ):
                warn(
                    f"Tree name {self.name!r} exceeds RNA limits and was "
                    f"trimmed to {trimmed!r}."
                )
                self.name = trimmed
                clsname = trimmed_cls
                needs_length_trim = False

        conflict_cls = (
            trimmed_cls if needs_length_trim and trimmed_cls else clsname
        )
        old_clsname = make_valid_name(self.old_name) if self.old_name else ""
        if clsname.lower() in existing_trees or needs_length_trim:
            if (
                conflict_cls
                and conflict_cls.lower() in existing_trees
                and self.old_name
                and old_clsname
                and old_clsname.lower() not in existing_trees
            ):
                conflict = existing_trees[conflict_cls.lower()]
                error(
                    f"Tree name {self.name!r} conflicts with "
                    f"existing tree {conflict.name!r}!"
                )
                self.name = self.old_name
                if self.name == self.old_name:
                    return
                clsname = make_valid_name(self.name)
                needs_length_trim = _exceeds_limits(clsname)
            if clsname.lower() in existing_trees or needs_length_trim:
                base_name = self.name
                suffix = 1
                while True:
                    suffix_str = f"_{suffix}"
                    max_base_bytes = max(
                        0, max_id_bytes - len(suffix_str.encode("utf-8"))
                    )
                    trimmed = (
                        base_name.encode("utf-8")[:max_base_bytes]
                        .decode("utf-8", errors="ignore")
                    )
                    trimmed_valid = make_valid_name(trimmed)
                    if (
                        clsname
                        and (
                            not trimmed_valid
                            or len(trimmed_valid)
                            < min(len(clsname), max_base_bytes) // 2
                        )
                    ):
                        trimmed = clsname[:max_base_bytes]
                    candidate = f"{trimmed}{suffix_str}"
                    candidate_cls = make_valid_name(candidate)
                    if (
                        _is_valid_ident(candidate_cls)
                        and candidate_cls.lower() not in existing_trees
                        and candidate not in bpy.data.node_groups
                    ):
                        break
                    suffix += 1
                if candidate != base_name:
                    warn(
                        f"Tree name {base_name!r} was adjusted to "
                        f"{candidate!r} to avoid naming collisions or RNA "
                        "length limits."
                    )
                self.name = candidate
                clsname = make_valid_name(self.name)

        old_module = f"nl_{old_clsname.lower()}" if old_clsname else ""
        new_module = f"nl_{clsname.lower()}"

        def _get_local_text(name):
            return next(
                (
                    t
                    for t in bpy.data.texts
                    if t.name == name and t.library is None
                ),
                None,
            )

        if update:
            from ..generator.tree_code_generator import (
                generate_logic_node_code,
            )
            had_new_text_before = (
                _get_local_text(f"{new_module}.py") is not None
            )
            try:
                generate_logic_node_code()
            except Exception as ex:
                error(
                    f"Failed to generate code while updating tree "
                    f"{self.name!r}: {ex}"
                )
                if (
                    self.old_name
                    and _is_valid_ident(make_valid_name(self.old_name))
                ):
                    self.name = self.old_name
                else:
                    self.old_name = self.name
                if new_module != old_module and not had_new_text_before:
                    still_active = any(
                        isinstance(t, LogicNodeTree)
                        and t.library is None
                        and f"nl_{make_valid_name(t.name).lower()}"
                        == new_module
                        for t in bpy.data.node_groups
                    )
                    still_ref = any(
                        c.module == new_module
                        for o in bpy.data.objects
                        if o.library is None
                        for c in o.game.components
                    )
                    if not still_active and not still_ref:
                        sys.modules.pop(new_module, None)
                        orphan_text = _get_local_text(f"{new_module}.py")
                        if orphan_text is not None:
                            bpy.data.texts.remove(orphan_text)
                return
            for tree in bpy.data.node_groups:
                if isinstance(tree, LogicNodeTree) and tree.library is None:
                    tree_cls = make_valid_name(tree.name)
                    if tree_cls:
                        sys.modules.pop(f"nl_{tree_cls.lower()}", None)
        if not self.old_name:
            add_tree_to_active_objects(self)

        def _in_view_layer(vl, target):
            if vl is None:
                return False
            return vl.objects.get(target.name) == target or (
                target.name in vl.objects
                and any(o == target for o in vl.objects)
            )

        def _snapshot_comp_props(comp):
            saved = []
            for p in getattr(comp, "properties", ()):
                val = getattr(p, "value", None)
                if not (
                    val is None
                    or isinstance(
                        val, (str, bytes, int, float, bool, bpy.types.ID)
                    )
                ):
                    try:
                        val = tuple(val)
                    except TypeError:
                        pass
                saved.append((p.name, val))
            return saved

        def _restore_comp_props(comp, saved):
            for pname, val in saved:
                new_p = comp.properties.get(pname)
                if new_p is not None:
                    try:
                        new_p.value = val
                    except Exception:
                        pass

        def _find_target_view_layer(target):
            cur_sc = getattr(bpy.context, "scene", None)
            cur_vl = getattr(bpy.context, "view_layer", None)
            if cur_sc is not None and _in_view_layer(cur_vl, target):
                return cur_sc, cur_vl
            for sc in bpy.data.scenes:
                for vl in sc.view_layers:
                    if _in_view_layer(vl, target):
                        return sc, vl
            return None, None

        def _retarget_component(obj, comp_idx, m_cls, m_mod):
            new_comp_name = f"{new_module}.{clsname}"
            saved_props = _snapshot_comp_props(obj.game.components[comp_idx])
            target_sc, target_vl = _find_target_view_layer(obj)
            override = {"object": obj, "active_object": obj}
            prev_active = None
            active_switched = False
            removed = False
            logic_ops = bpy.ops.logic
            try:
                if target_sc is not None and target_vl is not None:
                    override["scene"] = target_sc
                    override["view_layer"] = target_vl
                    prev_active = target_vl.objects.active
                    try:
                        target_vl.objects.active = obj
                        active_switched = True
                    except RuntimeError:
                        override.pop("scene", None)
                        override.pop("view_layer", None)
                with bpy.context.temp_override(**override):
                    if not (
                        logic_ops.python_component_remove.poll()
                        and logic_ops.python_component_register.poll()
                    ):
                        warn(
                            f"Cannot update component on {obj.name!r}: "
                            "object is not in an editable view layer."
                        )
                        return False
                    res_rem = logic_ops.python_component_remove(index=comp_idx)
                    if res_rem != {"FINISHED"}:
                        raise RuntimeError(f"remove returned {res_rem!r}")
                    removed = True
                    res_reg = logic_ops.python_component_register(
                        component_name=new_comp_name
                    )
                    if res_reg != {"FINISHED"}:
                        raise RuntimeError(f"register returned {res_reg!r}")
                    new_comp = next(
                        (
                            c
                            for c in reversed(obj.game.components)
                            if c.name == clsname and c.module == new_module
                        ),
                        None,
                    )
                    if new_comp is not None:
                        _restore_comp_props(new_comp, saved_props)
                    return True
            except Exception as ex:
                if (
                    removed
                    and m_mod != new_module
                    and _get_local_text(f"{m_mod}.py") is not None
                ):
                    try:
                        with bpy.context.temp_override(**override):
                            if logic_ops.python_component_register.poll():
                                old_comp_name = f"{m_mod}.{m_cls}"
                                logic_ops.python_component_register(
                                    component_name=old_comp_name
                                )
                                restored = next(
                                    (
                                        c
                                        for c in reversed(obj.game.components)
                                        if c.name == m_cls
                                        and c.module == m_mod
                                    ),
                                    None,
                                )
                                if restored is not None:
                                    _restore_comp_props(restored, saved_props)
                    except Exception:
                        pass
                error(
                    f"Failed to update component on {obj.name!r} "
                    f"to {new_comp_name!r}: {ex}"
                )
                return False
            finally:
                if active_switched and target_vl is not None:
                    target_vl.objects.active = prev_active

        has_new_text = _get_local_text(f"{new_module}.py") is not None

        any_comp_failed = False
        had_obj_ref = False
        candidate_old_modules = {old_module} if old_module else set()
        for obj in bpy.data.objects:
            if obj.library is not None:
                continue
            for ref in obj.logic_trees:
                if ref.tree == self:
                    had_obj_ref = True
                    ref_clsname = (
                        make_valid_name(ref.tree_name) if ref.tree_name else ""
                    )
                    ref_module = (
                        f"nl_{ref_clsname.lower()}" if ref_clsname else ""
                    )
                    src_pairs = []
                    if old_clsname and old_clsname != clsname:
                        src_pairs.append((old_clsname, old_module))
                    if (
                        ref_clsname
                        and ref_clsname != clsname
                        and (ref_clsname, ref_module) not in src_pairs
                    ):
                        src_pairs.append((ref_clsname, ref_module))

                    comp_idx = None
                    matched_clsname = old_clsname
                    matched_module = old_module
                    for s_cls, s_mod in src_pairs:
                        idx = next(
                            (
                                i
                                for i, c in enumerate(obj.game.components)
                                if c.name == s_cls and c.module == s_mod
                            ),
                            None,
                        )
                        if idx is not None:
                            comp_idx = idx
                            matched_clsname = s_cls
                            matched_module = s_mod
                            candidate_old_modules.add(s_mod)
                            break

                    comp_updated = comp_idx is None
                    if (
                        comp_idx is None
                        and ref_module
                        and ref_module != new_module
                    ):
                        candidate_old_modules.add(ref_module)
                    if comp_idx is not None:
                        if not has_new_text:
                            warn(
                                f"Cannot update component on {obj.name!r}: "
                                f"script {new_module}.py not generated."
                            )
                        else:
                            comp_updated = _retarget_component(
                                obj, comp_idx, matched_clsname, matched_module
                            )
                    if comp_updated:
                        ref.tree_name = self.name
                        prop_candidates = (
                            [matched_clsname]
                            if comp_idx is not None
                            else [s_cls for s_cls, _ in src_pairs]
                        )
                        for p_cls in prop_candidates:
                            if p_cls and p_cls != clsname:
                                prop = obj.game.properties.get(
                                    f"NL__{p_cls}"
                                )
                                if prop:
                                    prop.name = f"NL__{clsname}"
                                    break
                    else:
                        any_comp_failed = True

        cleanup_modules = {
            mod for mod in candidate_old_modules if mod and mod != new_module
        }
        if cleanup_modules:
            active_modules = {
                f"nl_{make_valid_name(tree.name).lower()}"
                for tree in bpy.data.node_groups
                if isinstance(tree, LogicNodeTree) and tree.library is None
            }
            for stale_mod in cleanup_modules:
                still_referenced = any(
                    c.module == stale_mod
                    for obj in bpy.data.objects
                    if obj.library is None
                    for c in obj.game.components
                )
                if stale_mod not in active_modules and not still_referenced:
                    sys.modules.pop(stale_mod, None)
                    text = _get_local_text(f"{stale_mod}.py")
                    if text is not None:
                        bpy.data.texts.remove(text)

        is_duplicate = bool(
            old_clsname
            and old_clsname.lower() in existing_trees
            and not had_obj_ref
        )
        if self.old_name != "" and not any_comp_failed and not is_duplicate:
            success(f"Successfully Renamed {self.old_name} to {self.name}")
        self.old_name = self.name

    def mark_invalid_links(self):
        '''Mark invalid links, must be called from a timer'''
        for link in self.links:
            if hasattr(link.to_socket, 'validate') and not link.to_socket.skip_validation:
                link.to_socket.validate(link, link.from_socket, self)

    def interface_update(self, context: Context) -> None:
        self.group_update(context)
        return super().interface_update(context)

    def update_draw(self, context):
        for n in self.nodes:
            if hasattr(n, 'update_draw'):
                n.update_draw(context)

    def color_sockets(self):
        for n in filter(lambda n: isinstance(n, NodeReroute), self.nodes):
            outsocket = n.outputs[0]
            insocket = n.inputs[0]

            outlinks = outsocket.links
            inlinks = insocket.links
            if not insocket.is_linked or isinstance(inlinks[0].from_node, NodeReroute):
                # print('trying to source type from another reroute')
                continue
            from_socket = inlinks[0].from_socket
            insocket.type = from_socket.type
            outsocket.type = from_socket.type
            outsocket.display_shape = 'SQUARE'
    
            # print(from_socket.type)
            # print(insocket.type)

    def update(self):
        bpy.app.timers.register(self.mark_invalid_links)
        start = time()
        self.changes_staged = True
    
        for n in self.nodes:
            n.update()
        self.color_sockets()
