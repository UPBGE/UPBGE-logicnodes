import bpy
import sys
from .props.propertyfilter import LogicNodesPropertyFilter
from .props.customnode import CustomNodeReference


_uplogic_versions = [
    ('latest', 'Latest', 'Download the latest version'),
    None,
    ('1.9.5', '1.9.5', 'Suitable for Logic Nodes 2.4'),
    ('2.0.1', '2.0.1', 'Suitable for Logic Nodes 3.0'),
    ('3.2', '3.2', 'Suitable for Logic Nodes 3.2'),
    ('3.2.1', '3.2.1', 'Suitable for Logic Nodes 3.2.1'),
    ('4.5', '4.5', 'Suitable for Logic Nodes 4.5'),
    ('4.5.2', '4.5.2', 'Suitable for Logic Nodes 4.5.2'),
    ('5.1.1', '5.1.1', 'Suitable for Logic Nodes 5.0.1')
]


class LogicNodesAddonPreferences(bpy.types.AddonPreferences):
    bl_idname = 'bge_netlogic'

    project_path: bpy.props.StringProperty(name='Project Path', subtype='FILE_PATH')
    copy_engine: bpy.props.BoolProperty(name='Copy Engine', default=True)
    use_symlink: bpy.props.BoolProperty(name='As Symlink', default=True, description='Engine will not actually be copied, but a symlink will be created to have the engine available from the project path')
    module_name: bpy.props.StringProperty(name='Module Name', description='Name under which data/scripts is importable. Defaults to the project folder name')
    link_scripts: bpy.props.BoolProperty(name='Link Scripts Module', default=True, description='Link data/scripts into the engine site-packages so it is importable as a module and packed on build')
    build_exclude: bpy.props.StringProperty(name='Build Excludes', description='Initial entries (space separated, wildcards allowed) for the project\'s build_exclude.txt. Missing entries are added whenever build files are written; edit build_exclude.txt directly for anything else')

    use_reload_text: bpy.props.BoolProperty(default=True)
    auto_switch_trees: bpy.props.BoolProperty(default=True, description='Automatically switch to relevant logic trees when selecting objects')
    uplogic_version: bpy.props.EnumProperty(items=_uplogic_versions, default='5.1.1', name='Uplogic Version')
    use_node_debug: bpy.props.BoolProperty(default=True)
    use_node_notify: bpy.props.BoolProperty(default=True)
    prop_filter: bpy.props.PointerProperty(type=LogicNodesPropertyFilter)
    use_fmod_nodes: bpy.props.BoolProperty(name='FMOD Support', description='')

    custom_logic_nodes: bpy.props.CollectionProperty(
        type=CustomNodeReference
    )

    def draw(self, context):
        layout = self.layout
        box = layout.box()
        col = box.column()
        col.label(
            text='Logic Nodes require the uplogic module, please install if missing.',
            icon='CHECKMARK' if 'uplogic' in sys.modules else 'ERROR'
        )
        row = col.row(align=True)
        row.operator('logic_nodes.install_uplogic', icon='IMPORT')
        row.prop(self, 'uplogic_version', text='')
        main_row = layout.row()
        col = main_row.column()
        col.prop(
            self,
            'use_reload_text',
            text="Reload Scripts on Game Start"
        )
        col.prop(
            self,
            'auto_switch_trees',
            text="Auto-switch logic trees"
        )
        col.prop(
            self,
            'use_node_notify',
            text="Notifications"
        )
        col.prop(
            self,
            'use_node_debug',
            text="Debug Mode (Print Errors to Console)"
        )
        col.separator()
        col.label(text='Additional Nodes')
        box = col.box()
        row = box.row(align=True)
        row.prop(self, 'use_fmod_nodes')
        if self.use_fmod_nodes:
            row.operator('logic_nodes.install_pyfmodex', icon='URL', text='Install')
        col.separator()
        link_row = col.row(align=True)
        link_row.operator("logic_nodes.open_github", icon="URL")
        link_row.operator("logic_nodes.open_donate", icon="FUND")
        contrib_row = col.row()
        contrib_row.label(text='Contributors: VUAIEO, Simon, L_P, p45510n')
