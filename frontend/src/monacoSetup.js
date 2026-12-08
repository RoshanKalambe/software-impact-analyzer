import * as monaco from "monaco-editor";
import editorWorker from "monaco-editor/editor/editor.worker?worker";
import jsonWorker from "monaco-editor/language/json/json.worker?worker";
import cssWorker from "monaco-editor/language/css/css.worker?worker";
import htmlWorker from "monaco-editor/language/html/html.worker?worker";
import tsWorker from "monaco-editor/language/typescript/ts.worker?worker";

self.MonacoEnvironment = {
    getWorker(_, label) {
        if (label === "json") return new jsonWorker();
        if (label === "css" || label === "scss" || label === "less") return new cssWorker();
        if (label === "html" || label === "handlebars" || label === "razor") return new htmlWorker();
        if (label === "typescript" || label === "javascript") return new tsWorker();
        return new editorWorker();
    },
};

monaco.editor.defineTheme("sia-dark", {
    base: "vs-dark",
    inherit: true,
    rules: [],
    colors: {
        "editor.background": "#0c1424",
        "editor.foreground": "#f8fafc",
        "editorLineNumber.foreground": "#8493a8",
        "editorLineNumber.activeForeground": "#a7c7e7",
        "editor.selectionBackground": "#a7c7e733",
        "editor.inactiveSelectionBackground": "#17243a",
        "editor.lineHighlightBackground": "#131f33",
        "editor.lineHighlightBorder": "#17243a",
        "editorWidget.background": "#1e2d45",
        "editorWidget.border": "#2b3a50",
        "minimap.background": "#0c1424",
        "scrollbarSlider.background": "#2b3a50",
        "scrollbarSlider.hoverBackground": "#3b4a63",
        "scrollbarSlider.activeBackground": "#4a5f80",
        "editorGutter.background": "#0c1424",
    },
});

export default monaco;
