// The QA host reads the foreground before requesting the native CARD relaunch.
window.ribbonTestEvent = {
  content: null,
  read: function (detail) {
    this.content = null;
    if (
      detail &&
      Object.keys(detail).length === 1 &&
      typeof detail.ribbonTestContent === 'boolean'
    ) {
      this.content = detail.ribbonTestContent;
      return {};
    }
    return detail;
  }
};
