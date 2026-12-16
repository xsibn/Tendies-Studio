from localization import tr
from PyQt6.QtWidgets import *
from PyQt6.QtCore import Qt,QSize
from PyQt6.QtGui import QPixmap,QIcon
import base64

def preview_pixmap(data,limit):
    pix=QPixmap()
    pix.loadFromData(base64.b64decode(data))
    if max(pix.width(),pix.height())>limit:
        return pix.scaled(limit,limit,Qt.AspectRatioMode.KeepAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
    return pix


class ResourceList(QListWidget):
    def __init__(self,w):
        super().__init__();self.w=w;self.setAcceptDrops(True);self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection);self.setIconSize(QSize(48,48));self.itemDoubleClicked.connect(lambda _:w.add_assets())
    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls() and not self.w.view_only:e.acceptProposedAction()
    def dragMoveEvent(self,e):self.dragEnterEvent(e)
    def dropEvent(self,e):
        if e.mimeData().hasUrls() and not self.w.view_only:
            self.w.import_assets([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]);e.acceptProposedAction()
    def reload(self):
        selected={i.data(Qt.ItemDataRole.UserRole) for i in self.selectedItems()};self.clear()
        previous=getattr(self,'icons',{})
        self.icons={}
        for a in self.w.p.get('assets',[]):
            key=(a['id'],hash(a['image']))
            icon=previous.get(key)
            if icon is None:icon=QIcon(preview_pixmap(a['image'],96))
            self.icons[key]=icon
            item=QListWidgetItem(icon,a['name']+(tr('  • Видео') if a['kind']=='video' else ''))
            item.setData(Qt.ItemDataRole.UserRole,a['id'])
            self.addItem(item)
            item.setSelected(a['id'] in selected)
