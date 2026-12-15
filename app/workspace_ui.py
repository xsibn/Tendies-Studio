"""Navigation and keyboard access for the editor."""
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QKeySequence, QFontDatabase
from PyQt6.QtWidgets import (QDialog,QVBoxLayout,QLineEdit,QListWidget,
    QToolButton,QPushButton,QAbstractSpinBox,QApplication)
from motion_ui import tx
from localization import tr
import json
from pathlib import Path

STYLE = """
QPushButton, QToolButton {
 background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #323440,stop:1 #272936);
 border:1px solid #424252; border-radius:6px; padding:5px 8px; font-weight:500;
}
QPushButton:hover,QToolButton:hover {background:#423952;border-color:#b4a7d6}
QPushButton:pressed,QToolButton:pressed {background:#111219;padding-top:6px;padding-bottom:4px}
QPushButton:focus,QLineEdit:focus,QDoubleSpinBox:focus,QComboBox:focus {border:1px solid #b4a7d6}
QToolButton[section="true"] {background:#242531;color:#e4d9ff;border:0;border-left:3px solid #393b4a;font-weight:600;padding:5px}
QToolButton[section="true"]:checked {border-left:3px solid #b4a7d6;background:#282435}
QToolButton[section="true"]:hover {background:#423952}
QPushButton[inspector="true"] {text-align:left;padding-left:10px}
QPushButton#applyKey,QPushButton#motionLaunch {background:#423952;color:#f5edff;border:1px solid #73628e;font-weight:600}
QPushButton#applyKey:hover,QPushButton#motionLaunch:hover {border-color:#b4a7d6}
QDoubleSpinBox,QLineEdit {background:#191b24;padding:4px 6px}
QDockWidget::title {padding:5px 8px;background:#1e202a;color:#e4d9ff}
QListWidget#commands::item {padding:7px;border-radius:4px}
QListWidget#commands::item:selected {background:#423952;color:#f5edff}
QLineEdit#query {padding:9px;font-size:14px}
"""


def stylesheet():
    installed = QFontDatabase.families()
    for family in ('Inter','Segoe UI Variable Text','Segoe UI','Noto Sans','DejaVu Sans'):
        if family in installed:
            return STYLE + 'QWidget {font-family:"'+family+'";}'
    return STYLE


def focus_parameter(w, widget):
    if w.view_only or w.busy:
        return
    if widget in w.spins.values() and not w.transform_target():
        w.statusBar().showMessage(tr('Выбрать слой'),2500)
        return
    w.inspector_dock.show()
    w.inspector_dock.raise_()
    for section in w.sections:
        if section.isAncestorOf(widget):
            section.toggle.setChecked(True)
    widget.setFocus()
    if hasattr(widget,'selectAll'):
        widget.selectAll()
    QTimer.singleShot(0,lambda:w.inspector_scroll.ensureWidgetVisible(widget,8,24))


def search(w):
    if w.busy:
        return
    dialog=QDialog(w)
    dialog.setWindowTitle(tx('Поиск команд','Find commands'))
    dialog.resize(510,410)
    layout=QVBoxLayout(dialog)
    field=QLineEdit()
    field.setObjectName('query')
    field.setPlaceholderText(tx('Введите название команды или параметра…','Search commands or settings…'))
    results=QListWidget()
    results.setObjectName('commands')
    layout.addWidget(field)
    layout.addWidget(results)
    entries=[]
    def add(text,fn):
        entries.append((text.replace('&',''),fn))
    def visit(menu,path):
        for action in menu.actions():
            if action is w.search_action or not action.isEnabled():
                continue
            if action.menu():
                visit(action.menu(),path+action.text()+'  ›  ')
            elif not action.isSeparator() and action.isEnabled():
                add(path+action.text(),action.trigger)
    for action in w.actions():
        if action.property('shortcut_name') and action.isEnabled() and action is not w.search_action:
            add(action.property('shortcut_name')+'    '+action.shortcut().toString(),action.trigger)
    if not w.view_only:
        for section in w.sections:
            if section.isHidden():
                continue
            prefix=section.toggle.text()+'  ›  '
            for button in section.findChildren(QPushButton):
                if button.menu():
                    visit(button.menu(),prefix)
                elif button.isEnabled() and not button.isHidden():
                    add(prefix+button.text(),button.click)
        add(tx('Проект · Название','Project · Name'),lambda:focus_parameter(w,w.title))
        for key,widget in w.params.items():
            add(w.project_title+'  ›  '+widget.parentWidget().layout().labelForField(widget).text(),
                lambda x=widget:focus_parameter(w,x))
        add(tr('Устройство')+'  ›  iPhone',lambda:focus_parameter(w,w.device))
        for button in w.layers.parentWidget().findChildren(QPushButton):
            if button.menu():
                visit(button.menu(),tr('Слои')+'  ›  ')
    for action in w.menuBar().actions():
        if action.menu():
            visit(action.menu(),action.text()+'  ›  ')
    matches=[]
    def update(query):
        results.clear()
        matches.clear()
        for name,fn in entries:
            if all(word in name.casefold() for word in query.casefold().split()):
                results.addItem(name)
                matches.append(fn)
        results.setCurrentRow(0)
    field.textChanged.connect(update)
    field.returnPressed.connect(dialog.accept)
    results.itemActivated.connect(dialog.accept)
    for key,step in [('Down',1),('Up',-1)]:
        action=QAction(field)
        action.setShortcut(QKeySequence(key))
        action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
        action.triggered.connect(lambda checked=False,s=step:results.setCurrentRow(
            max(0,min(len(matches)-1,results.currentRow()+s))))
        field.addAction(action)
    update('')
    if dialog.exec() and results.currentRow()>=0:
        w.activateWindow()
        QTimer.singleShot(0,matches[results.currentRow()])
    dialog.deleteLater()


def install(w):
    from professional_ui import shortcuts
    import motion_ui
    old=[a for a in w.actions() if a.property('shortcut_name')]
    for action,label in zip(old,[tx('Отмена инструмента','Cancel tool'),tr('Отменить'),tr('Повторить'),
            tr('Сохранить'),tr('Открыть'),tx('Вписать холст','Fit canvas'),tx('Приблизить','Zoom in'),
            tx('Отдалить','Zoom out'),tx('Полный экран','Full screen')]):
        action.setProperty('shortcut_name',label)
    def bind(name,key,callback,editing=True):
        action=QAction(name,w)
        action.setProperty('shortcut_name',name)
        action.setShortcut(QKeySequence(key))
        action.triggered.connect(lambda checked=False:callback() if not w.busy else None)
        w.addAction(action)
        if editing:
            w.edit_buttons.append(action)
            action.setEnabled(not w.view_only)
        return action
    w.search_action=bind(tx('Поиск команд','Find commands'),'Ctrl+K',lambda:search(w),False)
    w.search_action.changed.connect(lambda:w.search_button.setText(
        tx('Поиск','Search')+'   '+w.search_action.shortcut().toString()))
    w.search_button.clicked.connect(lambda:search(w))
    w.search_button.setText(tx('Поиск','Search')+'   Ctrl+K')
    for key,hotkey,name in [('x','Alt+X','X'),('y','Alt+Y','Y'),('scale','Alt+S',tr('Масштаб')),
                            ('rotation','Alt+R',tr('Поворот °')),('opacity','Alt+T',tx('Прозрачность','Opacity'))]:
        widget=w.spins[key]
        action=bind(tr('Трансформация')+' · '+name,hotkey,lambda x=widget:focus_parameter(w,x))
        label=widget.parentWidget().layout().labelForField(widget)
        def hint(a=action,l=label,n=name):
            l.setText(n+'   '+a.shortcut().toString())
        action.changed.connect(hint)
        hint()
    bind(tx('Длительность','Duration'),'Alt+D',lambda:focus_parameter(w,w.params['duration']))
    bind(tr('Дублировать'),'Ctrl+D',lambda:w.duplicate() if w.layer() else None)
    bind('Motion Studio','Ctrl+M',lambda:motion_ui.edit(w))
    bind(tr('Эффекты'),'Ctrl+E',lambda:w.edit_effects() if w.layer() else None)
    bind(tr('Применить / Key'),'Ctrl+Return',w.apply)
    bind(tr('Экспорт .tendies'),'Ctrl+Shift+E',w.export,False)
    bind(tx('Пуск / стоп','Play / stop'),'Ctrl+Space',lambda:w.stop() if w.timer.isActive() else w.play(),False)
    w.workspace_menu.addSeparator()
    w.workspace_menu.addAction(w.search_action)
    w.workspace_menu.addAction(tr('Горячие клавиши'),lambda:shortcuts(w))
    actions=[a for a in w.actions() if a.property('shortcut_name')]
    try:
        values=json.loads((Path.home()/'.xsibn-shortcuts.json').read_text())
        if isinstance(values,list) and len(values) in (len(old),len(actions)):
            assigned=set()
            for a,key in zip(actions,values):
                a.setShortcut(QKeySequence(key))
                assigned.add(a.shortcut().toString())
            for a in actions[len(values):]:
                if a.shortcut().toString() in assigned:
                    a.setShortcut(QKeySequence())
    except (OSError,ValueError,TypeError):
        pass

def decorate(w):
    from PyQt6.QtWidgets import QToolBar
    from PyQt6.QtGui import QPixmap,QIcon
    icons={
        tr('Новый'):'M5 2H15L20 7V22H5Z M15 2V7H20 M9 14H16 M12.5 10.5V17.5',
        tr('Открыть'):'M2 19V5H9L12 8H21V11 M2 19L5 11H22L19 19Z',
        tr('Сохранить'):'M3 3H17L21 7V21H3Z M8 3V9H16V3 M7 21V14H17V21',
        'iPhone':'M7 2H17Q19 2 19 4V20Q19 22 17 22H7Q5 22 5 20V4Q5 2 7 2Z M10 5H14 M11 19H13',
        tr('Экспорт .tendies'):'M12 16V2 M6 8L12 2L18 8 M3 14V21H21V14',
        tr('Сгруппировать'):'M2 2H15V15H2Z M9 15V22H22V9H15',
        tr('Добавить слой'):'M2 8L12 3L22 8L12 13Z M2 13L12 18L22 13 M2 17L12 22L22 17',
        tr('＋ Импорт файлов'):'M12 2V16 M6 10L12 16L18 10 M3 14V21H21V14',
        'Motion Studio…':'M2 17C8 17 7 6 13 6H21 M16 2L21 6L16 11 M2 21C12 21 9 12 14 12',
        tr('Эффекты'):'M3 6H21 M3 12H21 M3 18H21 M7 3V9 M17 9V15 M10 15V21',
        tr('График'):'M3 3V21H21 M5 17C15 17 8 6 21 6',
        tr('Отменить'):'M9 5L3 11L9 17 M4 11H14Q21 11 21 19',
        tr('Повторить'):'M15 5L21 11L15 17 M20 11H10Q3 11 3 19',
        tr('Применить / Key'):'M3 12L9 18L21 5',
        'Play':'M6 3L20 12L6 21Z',
        'Stop':'M5 5H19V19H5Z',
        'Previous frame':'M5 4V20 M19 4L8 12L19 20Z',
        'Next frame':'M19 4V20 M5 4L16 12L5 20Z',
        'search':'M17 10A7 7 0 1 1 3 10A7 7 0 1 1 17 10 M15 15L22 22'
    }
    def icon(key):
        color='#171421' if key==tr('Экспорт .tendies') else '#c9b9ef'
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24"><path d="{icons[key]}" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>'
        pix=QPixmap()
        pix.loadFromData(svg.encode(),'SVG')
        return QIcon(pix)
    for action in w.findChild(QToolBar,'projectToolbar').actions():
        if action.text() in icons:
            action.setIcon(icon(action.text()))
    for button in w.findChildren(QPushButton):
        key=button.property("transport") or button.text()
        if key in icons:
            button.setIcon(icon(key))
            if button.text():button.setText(key.lstrip('＋ '))
    w.search_button.setIcon(icon('search'))
