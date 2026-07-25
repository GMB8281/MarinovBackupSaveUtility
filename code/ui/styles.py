from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QPalette, QColor


def apply_style(app: QApplication):
    app.setStyle("Fusion")

    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(10, 22, 44))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(235, 242, 252))
    palette.setColor(QPalette.ColorRole.Base, QColor(12, 26, 50))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(18, 36, 66))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(235, 242, 252))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(235, 242, 252))
    palette.setColor(QPalette.ColorRole.Text, QColor(235, 242, 252))
    palette.setColor(QPalette.ColorRole.Button, QColor(20, 40, 74))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(235, 242, 252))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(255, 255, 255))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(0, 112, 209))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))

    app.setPalette(palette)

    app.setStyleSheet("""
        QWidget {
            font-family: "Noto Sans", "Segoe UI", "DejaVu Sans", sans-serif;
        }

        /* ------------------- fundo (degradê base PS4) ------------------- */

        #appCentral {
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #1a3765, stop:0.5 #0d2040, stop:1 #060f22);
        }

        /* --------------------------- cabeçalho -------------------------- */

        #titleLabel {
            font-size: 40px;
            font-weight: 600;
            color: #ffffff;
            background: transparent;
        }

        #clockTime {
            font-size: 30px;
            font-weight: 300;
            color: #eaf2ff;
            background: transparent;
        }

        #clockDate {
            font-size: 14px;
            color: #8fa9cf;
            background: transparent;
        }

        /* ---------------------------- textos ---------------------------- */

        #pathLabel {
            font-size: 19px;
            padding: 8px 4px;
            color: #a9c3e8;
            background: transparent;
        }

        #progressMessage {
            font-size: 32px;
            font-weight: 500;
            color: #ffffff;
            background: transparent;
        }

        #percentLabel {
            font-size: 22px;
            font-weight: 300;
            color: #bcd6f5;
            background: transparent;
        }

        /* Texto das linhas de jogo (widget interno da tela de Backup) */
        #gameRowName {
            font-size: 21px;
            font-weight: 600;
            color: #ffffff;
            background: transparent;
        }

        #gameRowPath {
            font-size: 15px;
            color: #a9c3e8;
            background: transparent;
        }

        /* ---------------------------- listas ---------------------------- */

        QListWidget {
            background: transparent;
            border: none;
            outline: none;
            font-size: 19px;
        }

        /* Tiles (menu principal, destinos, origens) */
        #tileGrid::item {
            background: rgba(255, 255, 255, 0.05);
            border: 2px solid rgba(255, 255, 255, 0.10);
            border-radius: 12px;
            margin: 8px;
            padding: 16px 10px;
            color: #dce8f8;
        }

        #tileGrid::item:selected:!active {
            background: rgba(255, 255, 255, 0.10);
            border: 2px solid rgba(160, 200, 255, 0.45);
            color: #ffffff;
        }

        #tileGrid::item:selected:active {
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #0d85ea, stop:1 #0057ab);
            border: 3px solid #ffffff;
            color: #ffffff;
        }

        /* Linhas (jogos, datas, explorador, customização) */
        #gameList::item {
            background: rgba(255, 255, 255, 0.035);
            border: 2px solid transparent;
            border-radius: 10px;
            margin: 4px 8px;
            padding: 12px 18px;
            color: #d7e4f6;
        }

        #gameList::item:selected:!active {
            background: rgba(0, 112, 209, 0.24);
            border: 2px solid rgba(140, 190, 255, 0.35);
            color: #ffffff;
        }

        #gameList::item:selected:active {
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #0d85ea, stop:1 #0057ab);
            border: 2px solid rgba(255, 255, 255, 0.9);
            color: #ffffff;
        }

        /* ---------------------------- botões ---------------------------- */

        QPushButton {
            background: rgba(255, 255, 255, 0.06);
            color: #e8f1fc;
            border: 2px solid rgba(255, 255, 255, 0.13);
            border-radius: 10px;
            padding: 13px 24px;
            font-size: 19px;
            font-weight: 500;
        }

        QPushButton:focus {
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #0d85ea, stop:1 #0057ab);
            border: 2px solid #ffffff;
            color: #ffffff;
        }

        QPushButton:pressed {
            background: #004a92;
        }

        QPushButton:disabled {
            color: #5f7396;
            background: rgba(255, 255, 255, 0.03);
            border: 2px solid rgba(255, 255, 255, 0.06);
        }

        QPushButton#kbKey {
            padding: 0px;
            font-size: 20px;
            border-radius: 8px;
        }

        QPushButton#kbSide {
            font-size: 21px;
            font-weight: 600;
        }

        /* Botão de excluir (canto direito das linhas de jogo) */
        QPushButton#deleteBtn {
            background: rgba(232, 72, 79, 0.12);
            border: 2px solid rgba(255, 110, 120, 0.40);
            border-radius: 10px;
            padding: 0px;
        }

        QPushButton#deleteBtn:focus {
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #e8484f, stop:1 #b62d3c);
            border: 2px solid #ffffff;
        }

        QPushButton#deleteBtn:pressed {
            background: #a02534;
        }

        /* --------------------- teclado (overlay PS4) -------------------- */

        #kbVeil {
            background: rgba(2, 7, 16, 0.62);
        }

        #kbPanel {
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 rgba(14, 30, 58, 0.97), stop:1 rgba(5, 12, 26, 0.99));
            border-top: 1px solid rgba(130, 185, 255, 0.28);
        }

        #kbTitle {
            font-size: 15px;
            color: #8fa9cf;
            background: transparent;
        }

        #kbDisplay {
            background: rgba(0, 0, 0, 0.38);
            border: 1px solid rgba(130, 185, 255, 0.32);
            border-radius: 10px;
            color: #ffffff;
            font-size: 30px;
            padding: 12px 22px;
        }

        /* ------------------------ barra de progresso -------------------- */

        QProgressBar {
            border: none;
            border-radius: 7px;
            background: rgba(255, 255, 255, 0.10);
            height: 14px;
            min-height: 14px;
            max-height: 14px;
            color: transparent;
        }

        QProgressBar::chunk {
            border-radius: 7px;
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 #3aa0ff, stop:1 #0070d1);
        }

        /* --------------------------- scrollbars ------------------------- */

        QScrollBar:vertical {
            background: transparent;
            width: 10px;
            margin: 4px 2px 4px 0;
        }

        QScrollBar::handle:vertical {
            background: rgba(255, 255, 255, 0.22);
            border-radius: 4px;
            min-height: 36px;
        }

        QScrollBar::handle:vertical:hover {
            background: rgba(255, 255, 255, 0.35);
        }

        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0px;
        }

        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
            background: transparent;
        }

        QScrollBar:horizontal {
            height: 0px;
        }
    """)