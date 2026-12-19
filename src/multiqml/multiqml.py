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

from pathlib import Path
from tempfile import TemporaryDirectory

from qgis.core import Qgis, QgsProject
from qgis.PyQt import uic
from qgis.PyQt.QtCore import (
    QCoreApplication,
    QSettings,
    QSize,
    QStringListModel,
    Qt,
    pyqtSlot,
)
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QMessageBox,
)

Ui_MultiQmlForm, _ = uic.loadUiType(
    str(Path(__file__).parent / "ui" / "multiqml_ui_base.ui")
)


# create the dialog
class MultiQmlDlg(QDialog, Ui_MultiQmlForm):
    def __init__(self, parent, iface):
        self.iface = iface

        QDialog.__init__(self, parent)
        self.setupUi(self)

        self._style_backups = TemporaryDirectory(prefix="multiqml-")
        self.finished.connect(self._style_backups.cleanup)

        self.mapLayers = list(QgsProject.instance().mapLayers().values())
        self.fileNameStyle = ""

        self.lvMapLayers.clicked.connect(self.doApplyStyleButtonEnabled)
        self.rbnRasterLayers.toggled.connect(self.doApplyStyleButtonEnabled)
        self.rbnVectorLayers.toggled.connect(self.doApplyStyleButtonEnabled)
        self.checkMakeDefault.stateChanged.connect(self.showWarning)

        self.loadMapLayers()
        self.readSettings()

    def showWarning(self):
        if self.checkMakeDefault.checkState() == Qt.CheckState.Checked:
            res = QMessageBox.warning(
                self,
                QCoreApplication.translate("MultiQmlDlg", "MultiQML"),
                QCoreApplication.translate(
                    "MultiQmlDlg",
                    "Enabling this option will cause overwriting of any existing QML files. Are you sure?",
                ),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if res != QMessageBox.StandardButton.Yes:
                self.checkMakeDefault.setCheckState(Qt.CheckState.Unchecked)

    @pyqtSlot()
    def on_pbnApplyStyle_clicked(self):
        def isRasterQml():
            with open(self.fileNameStyle, "rb") as qmlFile:
                return any(
                    b"<rasterproperties>" in line or b"<rasterrenderer" in line
                    for line in qmlFile
                )

        myLastUsedDir = self.settings.value("lastStyleDir", "", type=str)
        self.fileNameStyle = QFileDialog.getOpenFileName(
            self,
            QCoreApplication.translate("MultiQmlDlg", "Open style"),
            myLastUsedDir,
            QCoreApplication.translate(
                "MultiQmlDlg", "QGIS apply style file (*.qml)"
            ),
        )[0]

        if self.fileNameStyle != "":
            selected = self.lvMapLayers.selectedIndexes()
            for i in selected:
                layer = self.mapLayers[i.row()]

                if layer.type() == Qgis.LayerType.Vector and isRasterQml():
                    self.myPluginMessage(
                        QCoreApplication.translate(
                            "MultiQmlDlg",
                            'Unable to apply raster QML style "{style}" to vector layer "{layer}".',
                        ).format(style=self.fileNameStyle, layer=layer.name()),
                        "critical",
                    )
                    continue
                elif (
                    layer.type() == Qgis.LayerType.Raster
                ) and not isRasterQml():
                    self.myPluginMessage(
                        QCoreApplication.translate(
                            "MultiQmlDlg",
                            'Unable to apply vector QML style "{style}" to raster layer "{layer}".',
                        ).format(style=self.fileNameStyle, layer=layer.name()),
                        "critical",
                    )
                    continue

                message, isLoaded = self._load_qml(layer, self.fileNameStyle)

                if not isLoaded:
                    self.myPluginMessage(
                        QCoreApplication.translate(
                            "MultiQmlDlg",
                            'Unable to apply QML style "{style}" to layer "{layer}"\n{message}.',
                        ).format(
                            style=self.fileNameStyle,
                            layer=layer.name(),
                            message=message,
                        ),
                        "critical",
                    )

                if self.checkMakeDefault.isChecked():
                    layer.saveNamedStyle(layer.styleURI())

                self.iface.layerTreeView().refreshLayerSymbology(layer.id())
                layer.triggerRepaint()

            self.settings.setValue(
                "lastStyleDir", str(Path(self.fileNameStyle).parent)
            )
        else:
            self.myPluginMessage(
                QCoreApplication.translate(
                    "MultiQmlDlg", "A style was not applied."
                ),
                "information",
            )

    @pyqtSlot()
    def on_pbnRestoreDefaultStyle_clicked(self):
        selected = self.lvMapLayers.selectedIndexes()
        for i in selected:
            layer = self.mapLayers[i.row()]

            message, isLoaded = self._load_qml(
                layer, str(Path(self._style_backups.name) / f"{i.row()}.qml")
            )
            if not isLoaded:
                self.myPluginMessage(
                    QCoreApplication.translate(
                        "MultiQmlDlg",
                        'Unable to restore the initial style for layer "{layer}"\n{message}.',
                    ).format(layer=layer.name(), message=message),
                    "critical",
                )
                continue
            if self.checkMakeDefault.isChecked():
                layer.saveNamedStyle(layer.styleURI())
            self.iface.layerTreeView().refreshLayerSymbology(layer.id())
            layer.triggerRepaint()

    @pyqtSlot()
    def on_pbnSelectAllLayers_clicked(self):
        self.lvMapLayers.selectAll()
        self.pbnSelectAllLayers.setEnabled(True)
        self.pbnApplyStyle.setEnabled(True)

    def loadMapLayers(self):
        layersNameList = []
        for i, layer in enumerate(self.mapLayers):
            layersNameList.append(layer.name())
            layer.saveNamedStyle(
                str(Path(self._style_backups.name) / f"{i}.qml")
            )

        self.lvMapLayers.setModel(QStringListModel(layersNameList, self))
        self.lvMapLayers.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection
        )
        self.lvMapLayers.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        if self.lvMapLayers.model().rowCount() == 0:
            self.pbnSelectAllLayers.setEnabled(False)

    @pyqtSlot()
    def on_pbnClose_clicked(self):
        self.writeSettings()
        self.close()

    def doApplyStyleButtonEnabled(self):
        if len(self.lvMapLayers.selectedIndexes()) == 0:
            self.pbnApplyStyle.setEnabled(False)
        else:
            self.pbnApplyStyle.setEnabled(True)

    @pyqtSlot(bool)
    def on_rbnRasterLayers_toggled(self, checked):
        if checked:
            for i, layer in enumerate(self.mapLayers):
                self.lvMapLayers.setRowHidden(
                    i, layer.type() == Qgis.LayerType.Vector
                )

    @pyqtSlot(bool)
    def on_rbnVectorLayers_toggled(self, checked):
        if not checked:
            return
        for i, layer in enumerate(self.mapLayers):
            self.lvMapLayers.setRowHidden(
                i, layer.type() == Qgis.LayerType.Raster
            )

    def readSettings(self):
        self.settings = QSettings("NextGIS", "MultiQml")
        self.resize(self.settings.value("size", QSize(330, 230)))
        # self.move(self.settings.value("pos", QPoint(0, 0)))  # May cause an error on first run
        self.rbnRasterLayers.setChecked(
            self.settings.value("isRasterChecked", True, type=bool)
        )
        self.rbnVectorLayers.setChecked(
            self.settings.value("isVectorChecked", False, type=bool)
        )
        # self.checkMakeDefault.setCheckState( self.settings.value( "saveDefault", 0, type=int ) )

    def writeSettings(self):
        self.settings = QSettings("NextGIS", "MultiQml")
        self.settings.setValue("size", self.size())
        self.settings.setValue("pos", self.pos())
        self.settings.setValue(
            "isRasterChecked", self.rbnRasterLayers.isChecked()
        )
        self.settings.setValue(
            "isVectorChecked", self.rbnVectorLayers.isChecked()
        )
        # self.settings.setValue( "saveDefault", self.checkMakeDefault.checkState() )

    def myPluginMessage(self, msg, type):
        if type == "information":
            QMessageBox.information(
                self,
                QCoreApplication.translate("MultiQmlDlg", "Information"),
                msg,
            )
        elif type == "critical":
            QMessageBox.critical(
                self, QCoreApplication.translate("MultiQmlDlg", "Error"), msg
            )

    @staticmethod
    def _load_qml(layer, path):
        if layer.type() == Qgis.LayerType.Vector:
            # Use the file even when the data source has a built-in style.
            return layer.loadNamedStyle(path, loadFromLocalDb=True)
        return layer.loadNamedStyle(path)
