import bpy
import os
from .interface import ui_panel
from ..utilities import project


@ui_panel
class LOGIC_NODES_PT_project_management(bpy.types.Panel):
    bl_idname = "LOGIC_NODES_PT_project_management"
    bl_label = "Project Management"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "output"

    @classmethod
    def poll(cls, context):
        return True

    def draw(self, context):
        prefs = bpy.context.preferences.addons['bge_netlogic'].preferences
        project_path = bpy.path.abspath(prefs.project_path)

        layout = self.layout
        layout.prop(prefs, 'project_path')

        c = layout.column()
        c.enabled = prefs.project_path != ''
        r = c.row()
        r.prop(prefs, 'copy_engine')
        # r.prop(prefs, 'use_symlink')
        r.prop(prefs, 'link_scripts')

        module_name = project.get_module_name(prefs, project_path) if prefs.project_path else ''
        c.prop(prefs, 'module_name', placeholder=module_name)
        c.prop(prefs, 'build_exclude')

        c.operator('logic_nodes.generate_project')
        r = c.row(align=True)
        r.operator('logic_nodes.link_scripts_module', icon='LINKED')
        r.operator('logic_nodes.update_build_files', icon='FILE_REFRESH')

        if prefs.project_path and os.path.isdir(project_path):
            link_path = project.get_module_link(project_path, module_name)
            linked = project.is_link(link_path)
            c.label(
                text=f'{module_name} {"linked" if linked else "not linked"}: {link_path}',
                icon='CHECKMARK' if linked else 'ERROR'
            )
