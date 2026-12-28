"use strict";
/**
 * 轻量、安全的 Markdown 渲染器（无第三方依赖，离线可用）。
 * 先对原文做 HTML 转义，再应用 Markdown 规则，从根源避免 XSS；
 * 链接仅允许 http/https/mailto 协议。
 * 对外暴露：window.renderMarkdown(text) -> html 字符串
 */
(function (global) {
  function escapeHtml(text) {
    return String(text == null ? "" : text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function sanitizeUrl(rawUrl) {
    var url = rawUrl.trim();
    var probe = url.replace(/&amp;/g, "&");
    if (/^(https?:\/\/|mailto:)/i.test(probe)) {
      return url;
    }
    return null;
  }

  function inline(text) {
    var codes = [];
    text = text.replace(/`([^`]+)`/g, function (_m, code) {
      var token = "@@IC" + codes.length + "@@";
      codes.push("<code>" + code + "</code>");
      return token;
    });
    text = text.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    text = text.replace(/__([^_]+)__/g, "<strong>$1</strong>");
    text = text.replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>");
    text = text.replace(/(^|[^_])_([^_\n]+)_/g, "$1<em>$2</em>");
    text = text.replace(/~~([^~]+)~~/g, "<del>$1</del>");
    text = text.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, function (match, label, url) {
      var safe = sanitizeUrl(url);
      if (!safe) {
        return match;
      }
      return '<a href="' + safe + '" target="_blank" rel="noopener noreferrer">' + label + "</a>";
    });
    text = text.replace(/@@IC(\d+)@@/g, function (_m, index) {
      return codes[Number(index)];
    });
    return text;
  }

  function renderList(items, ordered) {
    var tag = ordered ? "ol" : "ul";
    var body = items
      .map(function (item) {
        return "<li>" + inline(item) + "</li>";
      })
      .join("");
    return "<" + tag + ">" + body + "</" + tag + ">";
  }

  function renderTable(rows) {
    var head = rows[0] || [];
    var body = rows.slice(1);
    var thead =
      "<thead><tr>" +
      head
        .map(function (cell) {
          return "<th>" + inline(cell) + "</th>";
        })
        .join("") +
      "</tr></thead>";
    var tbody = "";
    if (body.length) {
      tbody =
        "<tbody>" +
        body
          .map(function (row) {
            return (
              "<tr>" +
              row
                .map(function (cell) {
                  return "<td>" + inline(cell) + "</td>";
                })
                .join("") +
              "</tr>"
            );
          })
          .join("") +
        "</tbody>";
    }
    return "<table>" + thead + tbody + "</table>";
  }

  function render(source) {
    var escaped = escapeHtml(source).replace(/\r\n/g, "\n");
    var codeBlocks = [];
    escaped = escaped.replace(/```([^\n`]*)\n?([\s\S]*?)```/g, function (_m, _lang, code) {
      var token = "@@CODEBLOCK" + codeBlocks.length + "@@";
      codeBlocks.push('<pre class="md-pre"><code>' + code.replace(/\n$/, "") + "</code></pre>");
      return "\n" + token + "\n";
    });

    var lines = escaped.split("\n");
    var html = [];
    var paragraph = [];
    var listBuffer = [];
    var listOrdered = null;
    var tableBuffer = [];

    function flushParagraph() {
      if (paragraph.length) {
        html.push("<p>" + inline(paragraph.join("<br>")) + "</p>");
        paragraph = [];
      }
    }
    function flushList() {
      if (listBuffer.length) {
        html.push(renderList(listBuffer, listOrdered === true));
        listBuffer = [];
        listOrdered = null;
      }
    }
    function flushTable() {
      if (tableBuffer.length) {
        html.push(renderTable(tableBuffer));
        tableBuffer = [];
      }
    }
    function flushAll() {
      flushParagraph();
      flushList();
      flushTable();
    }

    for (var i = 0; i < lines.length; i++) {
      var line = lines[i];
      var codeMatch = line.match(/^@@CODEBLOCK(\d+)@@$/);
      if (codeMatch) {
        flushAll();
        html.push(codeBlocks[Number(codeMatch[1])]);
        continue;
      }
      if (/^\s*$/.test(line)) {
        flushAll();
        continue;
      }
      if (/^\s*([-*_])\1{2,}\s*$/.test(line)) {
        flushAll();
        html.push("<hr>");
        continue;
      }
      var heading = line.match(/^(#{1,6})\s+(.*)$/);
      if (heading) {
        flushAll();
        var level = heading[1].length;
        html.push("<h" + level + ">" + inline(heading[2]) + "</h" + level + ">");
        continue;
      }
      if (/^\s*&gt;\s?/.test(line)) {
        flushAll();
        html.push("<blockquote>" + inline(line.replace(/^\s*&gt;\s?/, "")) + "</blockquote>");
        continue;
      }
      if (/^\s*\|.*\|\s*$/.test(line)) {
        if (/^\s*\|[\s:|-]+\|\s*$/.test(line)) {
          continue;
        }
        flushParagraph();
        flushList();
        var cells = line
          .trim()
          .replace(/^\|/, "")
          .replace(/\|$/, "")
          .split("|")
          .map(function (cell) {
            return cell.trim();
          });
        tableBuffer.push(cells);
        continue;
      }
      flushTable();
      var unordered = line.match(/^\s*[-*+]\s+(.*)$/);
      if (unordered) {
        flushParagraph();
        if (listOrdered === true) {
          flushList();
        }
        listOrdered = false;
        listBuffer.push(unordered[1]);
        continue;
      }
      var ordered = line.match(/^\s*\d+\.\s+(.*)$/);
      if (ordered) {
        flushParagraph();
        if (listOrdered === false) {
          flushList();
        }
        listOrdered = true;
        listBuffer.push(ordered[1]);
        continue;
      }
      flushList();
      paragraph.push(line);
    }
    flushAll();
    return html.join("\n");
  }

  global.renderMarkdown = function (text) {
    return render(text);
  };
})(window);