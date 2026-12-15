"""Stable identifiers shared by the robot installer UI and worker."""


class RobotInstallAction:
    """Operation identifiers passed between the tab and its worker."""

    OBTAIN_ROOT = "obtain_root"
    STATUS = "status"
    ROBOT_MANAGER_ENABLE = "robot_manager_enable"
    ROBOT_MANAGER_DISABLE = "robot_manager_disable"
    REMOVE_ADB_SHELL = "remove_adb_shell"
    INSTALL_COMPONENT = "install_component"
    UNINSTALL_COMPONENT = "uninstall_component"
    WIFI_STATUS = "wifi_status"
    WIFI_ADD = "wifi_add"
    WIFI_REMOVE = "wifi_remove"
    KILL_ADB_SERVER = "kill_adb_server"
    ADB_SERVER_STATUS = "adb_server_status"

    ROBOT_ACTIONS = frozenset(
        {
            OBTAIN_ROOT,
            STATUS,
            ROBOT_MANAGER_ENABLE,
            ROBOT_MANAGER_DISABLE,
            REMOVE_ADB_SHELL,
            INSTALL_COMPONENT,
            UNINSTALL_COMPONENT,
            WIFI_STATUS,
            WIFI_ADD,
            WIFI_REMOVE,
        }
    )
    COMPONENT_ACTIONS = frozenset({INSTALL_COMPONENT, UNINSTALL_COMPONENT})
    ROBOT_MANAGER_ACTIONS = frozenset(
        {ROBOT_MANAGER_ENABLE, ROBOT_MANAGER_DISABLE}
    )
    WIFI_ACTIONS = frozenset({WIFI_STATUS, WIFI_ADD, WIFI_REMOVE})


class RobotInstallComponent:
    """Component identifiers used for UI state and installer dispatch."""

    SANGAM_DISCOVERY = "sangam-discovery"
    SANGAM_IO = "sangam-io"
    SANGAM_HEALTH = "sangam-health"
    ROBOT_MANAGER = "robotManager"

    INSTALLABLE = (SANGAM_DISCOVERY, SANGAM_IO, SANGAM_HEALTH)


class RobotModel:
    """Model identifiers returned by the compatibility probe."""

    VIOMI_V6 = "viomi.vacuum.v6"
    VIOMI_V7 = "viomi.vacuum.v7"
    VIOMI_V8 = "viomi.vacuum.v8"
    DUSTBUILDER_V6_DOWNGRADE = "dustbuilder.v6-downgrade"
    AUXCTRL_MANAGED = frozenset(
        {VIOMI_V6, VIOMI_V7, DUSTBUILDER_V6_DOWNGRADE}
    )


class RemoteEntryKind:
    """Values returned by the remote file inspection command."""

    ABSENT = "absent"
    FILE = "file"
    SYMLINK = "symlink"
    OTHER = "other"
