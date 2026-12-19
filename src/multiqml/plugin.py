# ******************************************************************************
#
# MultiQML
# ---------------------------------------------------------
# Apply uniform style from QML file to multiple raster or vector layers
#
# Copyright (C) 2008-2014 NextGIS (info@nextgis.org)
#
# This source is free software; you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free
# Software Foundation, either version 2 of the License, or (at your option)
# any later version.
#
# This code is distributed in the hope that it will be useful, but WITHOUT ANY
# WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE. See the GNU General Public License for more
# details.
#
# A copy of the GNU General Public License is available on the World Wide Web
# at <http://www.gnu.org/licenses/>. You can also obtain it by writing
# to the Free Software Foundation, 51 Franklin Street, Suite 500 Boston,
# MA 02110-1335 USA.
#
# ******************************************************************************
from configparser import ConfigParser, Error
from pathlib import Path

from qgis.core import QgsApplication, QgsSettings
from qgis.PyQt.QtCore import QCoreApplication, QLocale, QTranslator
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from multiqml.about_dialog import AboutDialog
from multiqml.multiqml import MultiQmlDlg


class MultiQmlPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.plugin_dir = Path(__file__).parent
        self._translator = None
        self.isMultiQmlRun = False

    def initGui(self):
        settings = QgsSettings()
        locale = QLocale.system().name()
        if settings.value("locale/overrideFlag", False, type=bool):
            locale = settings.value("locale/userLocale", locale, type=str)
        translation_path = (
            self.plugin_dir / "i18n" / f"multiqml_{locale[:2]}.qm"
        )
        translator = QTranslator()
        if translator.load(
            str(translation_path)
        ) and QCoreApplication.installTranslator(translator):
            self._translator = translator

        plugin_icon = QIcon(
            str(self.plugin_dir / "icons" / "multiqml_logo.svg")
        )
        self.actionRun = QAction(
            plugin_icon,
            QCoreApplication.translate("MultiQmlPlugin", "MultiQml"),
            self.iface.mainWindow(),
        )
        self.actionRun.setWhatsThis(
            QCoreApplication.translate(
                "MultiQmlPlugin",
                "Apply single qml style to multiple raster or vector layers",
            )
        )
        self.actionAbout = QAction(
            QgsApplication.getThemeIcon("mActionPropertiesWidget.svg"),
            QCoreApplication.translate("MultiQmlPlugin", "About"),
            self.iface.mainWindow(),
        )

        self.actionRun.triggered.connect(self.run)
        self.actionAbout.triggered.connect(self.about)

        self.iface.addToolBarIcon(self.actionRun)
        self._menu_name = QCoreApplication.translate(
            "MultiQmlPlugin", "&MultiQml"
        )
        self.iface.addPluginToMenu(self._menu_name, self.actionRun)
        self.iface.addPluginToMenu(self._menu_name, self.actionAbout)
        for action in self.iface.pluginMenu().actions():
            submenu = action.menu()
            if submenu is not None and self.actionRun in submenu.actions():
                submenu.setIcon(plugin_icon)
                break

        self._help_menu = self.iface.pluginHelpMenu()
        self.__show_help_action = QAction(
            plugin_icon,
            "MultiQml",
            self._help_menu,
        )
        self.__show_help_action.triggered.connect(self.about)
        self._help_menu.addAction(self.__show_help_action)

    def unload(self):
        self.iface.removeToolBarIcon(self.actionRun)
        self.iface.removePluginMenu(self._menu_name, self.actionRun)
        self.iface.removePluginMenu(self._menu_name, self.actionAbout)
        self._help_menu.removeAction(self.__show_help_action)

        self.actionRun.triggered.disconnect(self.run)
        self.actionAbout.triggered.disconnect(self.about)
        self.__show_help_action.triggered.disconnect(self.about)
        self.actionRun.deleteLater()
        self.actionAbout.deleteLater()
        self.__show_help_action.deleteLater()
        self.actionRun = self.actionAbout = self.__show_help_action = None

        if self._translator is not None:
            QCoreApplication.removeTranslator(self._translator)
            self._translator = None

    def run(self):
        if self.isMultiQmlRun:
            return

        dialog = MultiQmlDlg(self.iface.mainWindow(), self.iface)
        self.isMultiQmlRun = True
        try:
            dialog.exec()
        finally:
            self.isMultiQmlRun = False
            dialog.deleteLater()

    def about(self):
        dialog = AboutDialog(__package__, self.iface.mainWindow())
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def get_version(self):
        config = ConfigParser(interpolation=None)
        try:
            config.read(self.plugin_dir / "metadata.txt", encoding="utf-8")
            return config.get("general", "version", fallback="?")
        except (Error, OSError, UnicodeError):
            return "?"
